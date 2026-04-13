from __future__ import annotations

import logging
import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse

from src.api.dependencies import get_llm_provider, get_settings, get_vision_provider
from src.core.output_writer import write_results
from src.core.parser import parse_rubric, parse_student_responses
from src.core.scorer_pipeline import ScoringPipeline
from src.llm.vision import extract_handwritten_answers
from src.models import JobStatus

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api")

# In-memory job store (sufficient for v1)
jobs: dict[str, JobStatus] = {}


def _save_upload(file: UploadFile, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with open(dest, "wb") as f:
        shutil.copyfileobj(file.file, f)


@router.post("/upload")
async def upload_files(
    rubric: UploadFile = File(...),
    responses: UploadFile = File(...),
    images: list[UploadFile] | None = File(None),
    llm_provider: str = Form(""),
):
    """Upload rubric and student response files. Returns a job_id."""
    settings = get_settings()
    job_id = str(uuid.uuid4())
    job_dir = settings.upload_dir / job_id

    # Save rubric
    rubric_path = job_dir / "rubric.xlsx"
    _save_upload(rubric, rubric_path)

    # Save student responses
    responses_path = job_dir / "responses.xlsx"
    _save_upload(responses, responses_path)

    # Save scanned images if provided
    if images:
        images_dir = job_dir / "images"
        images_dir.mkdir(parents=True, exist_ok=True)
        for img in images:
            if img.filename:
                _save_upload(img, images_dir / img.filename)

    # Validate files eagerly
    try:
        rubric_data = parse_rubric(rubric_path)
        question_ids = [q.question_id for q in rubric_data]
        parse_student_responses(responses_path, question_ids)
    except ValueError as e:
        # Clean up on validation failure
        shutil.rmtree(job_dir, ignore_errors=True)
        raise HTTPException(status_code=422, detail=str(e))

    jobs[job_id] = JobStatus(
        job_id=job_id,
        status="pending",
        llm_provider_override=llm_provider if llm_provider else "",
    ) if False else JobStatus(job_id=job_id, status="pending")

    # Store provider override in a simple way
    if llm_provider:
        (job_dir / ".llm_provider").write_text(llm_provider)

    return {"job_id": job_id}


@router.post("/score/{job_id}")
async def start_scoring(job_id: str, background_tasks: BackgroundTasks):
    """Start scoring in the background."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found.")

    job = jobs[job_id]
    if job.status == "processing":
        raise HTTPException(status_code=409, detail="Job is already being processed.")

    job.status = "processing"
    background_tasks.add_task(_run_scoring, job_id)
    return {"status": "processing", "job_id": job_id}


@router.get("/status/{job_id}")
async def get_status(job_id: str):
    """Get the current status of a scoring job."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found.")
    return jobs[job_id].model_dump()


@router.get("/download/{job_id}")
async def download_result(job_id: str):
    """Download the scored Excel file."""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found.")

    job = jobs[job_id]
    if job.status != "complete":
        raise HTTPException(status_code=400, detail=f"Job is not complete. Current status: {job.status}")

    result_path = Path(job.result_file)
    if not result_path.exists():
        raise HTTPException(status_code=404, detail="Result file not found.")

    return FileResponse(
        path=str(result_path),
        filename="scored_results.xlsx",
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    )


@router.get("/health")
async def health_check():
    return {"status": "ok"}


def _run_scoring(job_id: str) -> None:
    """Background task that performs the actual scoring."""
    settings = get_settings()
    job = jobs[job_id]
    job_dir = settings.upload_dir / job_id

    try:
        # Check for provider override
        provider_override = None
        provider_file = job_dir / ".llm_provider"
        if provider_file.exists():
            provider_override = provider_file.read_text().strip() or None

        provider = get_llm_provider(settings, provider_override)

        # Parse inputs
        rubric = parse_rubric(job_dir / "rubric.xlsx")
        question_ids = [q.question_id for q in rubric]
        students = parse_student_responses(job_dir / "responses.xlsx", question_ids)

        job.total = len(students)

        # Process scanned images if present
        images_dir = job_dir / "images"
        if images_dir.exists():
            vision_provider = get_vision_provider(settings, provider_override)
            _process_images(images_dir, students, question_ids, vision_provider)

        # Set up progress callback
        def on_progress(completed: int, total: int):
            job.progress = completed
            job.total = total

        # Run scoring pipeline
        pipeline = ScoringPipeline(
            provider=provider,
            settings=settings,
            progress_callback=on_progress,
        )
        results = pipeline.run(rubric, students, job_id)

        # Write output
        output_path = settings.results_dir / job_id / "scored_results.xlsx"
        write_results(
            original_file=job_dir / "responses.xlsx",
            students=results,
            rubric=rubric,
            output_path=output_path,
        )

        job.status = "complete"
        job.result_file = str(output_path)
        job.progress = job.total

        # Clean up checkpoint
        pipeline.cleanup_checkpoint(job_id)

    except Exception as e:
        logger.exception(f"Scoring failed for job {job_id}")
        job.status = "failed"
        job.error = str(e)


def _process_images(
    images_dir: Path,
    students: list,
    question_ids: list[str],
    provider,
) -> None:
    """Process scanned images and merge extracted text into student responses."""
    image_extensions = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp", ".tiff"}

    for img_path in images_dir.iterdir():
        if img_path.suffix.lower() not in image_extensions:
            continue

        # Match image filename to student identity
        stem = img_path.stem  # e.g., "RollNo_12345"

        # Find matching student by checking identity values
        matched_student = None
        for student in students:
            for val in student.identity.values():
                if val and stem.lower() in val.lower() or val.lower() in stem.lower():
                    matched_student = student
                    break
            if matched_student:
                break

        if matched_student is None:
            logger.warning(f"No student match found for image: {img_path.name}")
            continue

        try:
            extracted = extract_handwritten_answers(img_path, question_ids, provider)
            # Merge extracted answers (only fill in empty responses)
            for qid, text in extracted.items():
                if qid in matched_student.responses and not matched_student.responses[qid]:
                    matched_student.responses[qid] = text
        except Exception as e:
            logger.error(f"Failed to extract answers from {img_path.name}: {e}")

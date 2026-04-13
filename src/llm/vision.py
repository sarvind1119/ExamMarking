from __future__ import annotations

import base64
import logging
from pathlib import Path

from src.llm.base import LLMProvider
from src.utils.retry import retry_with_backoff

logger = logging.getLogger(__name__)

PROMPT_TEMPLATE_PATH = Path("prompts/vision_extraction.txt")

MIME_TYPES = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".gif": "image/gif",
    ".bmp": "image/bmp",
    ".tiff": "image/tiff",
}


def _load_prompt_template() -> str:
    return PROMPT_TEMPLATE_PATH.read_text(encoding="utf-8")


def extract_handwritten_answers(
    image_path: Path,
    question_ids: list[str],
    provider: LLMProvider,
    max_retries: int = 3,
    retry_backoff: float = 2.0,
) -> dict[str, str]:
    """Extract handwritten answers from a scanned image using a vision LLM.

    Returns a dict mapping QuestionID to extracted text.
    """
    # Read and encode image
    image_data = image_path.read_bytes()
    image_b64 = base64.b64encode(image_data).decode("utf-8")
    mime_type = MIME_TYPES.get(image_path.suffix.lower(), "image/png")

    # Build prompt
    template = _load_prompt_template()
    prompt = template.format(question_ids=", ".join(question_ids))

    # Call vision LLM
    raw = retry_with_backoff(
        fn=lambda: provider.complete_with_image(prompt, image_b64, mime_type),
        max_retries=max_retries,
        backoff=retry_backoff,
    )

    data = LLMProvider.extract_json(raw)

    # Validate and clean results
    results: dict[str, str] = {}
    for qid in question_ids:
        if qid in data:
            results[qid] = str(data[qid]).strip()
        # Also check case-insensitive
        else:
            for key, val in data.items():
                if key.strip().lower() == qid.lower():
                    results[qid] = str(val).strip()
                    break

    return results

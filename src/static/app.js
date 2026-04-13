const uploadForm = document.getElementById('upload-form');
const uploadBtn = document.getElementById('upload-btn');
const uploadError = document.getElementById('upload-error');
const uploadSection = document.getElementById('upload-section');

const progressSection = document.getElementById('progress-section');
const progressBar = document.getElementById('progress-bar');
const progressText = document.getElementById('progress-text');
const progressError = document.getElementById('progress-error');

const downloadSection = document.getElementById('download-section');
const downloadBtn = document.getElementById('download-btn');
const summaryStats = document.getElementById('summary-stats');

let currentJobId = null;
let pollInterval = null;

uploadForm.addEventListener('submit', async (e) => {
    e.preventDefault();
    uploadError.classList.add('hidden');

    const rubric = document.getElementById('rubric-file').files[0];
    const responses = document.getElementById('responses-file').files[0];
    const images = document.getElementById('images-file').files;
    const llmProvider = document.getElementById('llm-provider').value;

    if (!rubric || !responses) {
        showError(uploadError, 'Please select both rubric and student response files.');
        return;
    }

    const formData = new FormData();
    formData.append('rubric', rubric);
    formData.append('responses', responses);
    if (images.length > 0) {
        for (const img of images) {
            formData.append('images', img);
        }
    }
    if (llmProvider) {
        formData.append('llm_provider', llmProvider);
    }

    uploadBtn.disabled = true;
    uploadBtn.textContent = 'Uploading...';

    try {
        // Step 1: Upload files
        const uploadRes = await fetch('/api/upload', { method: 'POST', body: formData });
        if (!uploadRes.ok) {
            const err = await uploadRes.json();
            throw new Error(err.detail || 'Upload failed');
        }
        const { job_id } = await uploadRes.json();
        currentJobId = job_id;

        // Step 2: Start scoring
        const scoreRes = await fetch(`/api/score/${job_id}`, { method: 'POST' });
        if (!scoreRes.ok) {
            const err = await scoreRes.json();
            throw new Error(err.detail || 'Failed to start scoring');
        }

        // Step 3: Show progress and start polling
        uploadSection.classList.add('hidden');
        progressSection.classList.remove('hidden');
        downloadSection.classList.add('hidden');
        startPolling(job_id);

    } catch (err) {
        showError(uploadError, err.message);
        uploadBtn.disabled = false;
        uploadBtn.textContent = 'Upload & Validate';
    }
});

function startPolling(jobId) {
    pollInterval = setInterval(async () => {
        try {
            const res = await fetch(`/api/status/${jobId}`);
            if (!res.ok) throw new Error('Failed to check status');
            const data = await res.json();

            if (data.status === 'processing') {
                const pct = data.total > 0 ? Math.round((data.progress / data.total) * 100) : 0;
                progressBar.style.width = `${pct}%`;
                progressText.textContent = `Scoring student ${data.progress} of ${data.total} (${pct}%)`;
            } else if (data.status === 'complete') {
                clearInterval(pollInterval);
                progressBar.style.width = '100%';
                progressText.textContent = 'Scoring complete!';

                // Show download section
                progressSection.classList.add('hidden');
                downloadSection.classList.remove('hidden');
                downloadBtn.href = `/api/download/${jobId}`;
                summaryStats.innerHTML = `
                    <p><strong>Students scored:</strong> ${data.total}</p>
                    <p><strong>Status:</strong> Complete</p>
                `;
            } else if (data.status === 'failed') {
                clearInterval(pollInterval);
                showError(progressError, `Scoring failed: ${data.error || 'Unknown error'}`);
                progressText.textContent = 'Scoring failed.';
            }
        } catch (err) {
            console.error('Polling error:', err);
        }
    }, 2000);
}

function showError(el, message) {
    el.textContent = message;
    el.classList.remove('hidden');
}

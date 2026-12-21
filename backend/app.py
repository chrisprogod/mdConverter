"""FastAPI backend: accepts uploads, runs conversions as background jobs, and serves the frontend.

Run with:  .venv/bin/uvicorn backend.app:app --reload
"""

import os
import uuid
from pathlib import Path

import httpx
from dotenv import load_dotenv
from fastapi import BackgroundTasks, FastAPI, File, HTTPException, UploadFile
from fastapi.responses import PlainTextResponse
from fastapi.staticfiles import StaticFiles

from backend.marker_client import submit, wait_for_result

load_dotenv()
API_KEY = os.environ.get("DATALAB_API_KEY")
FRONTEND_DIR = Path(__file__).resolve().parent.parent / "frontend"

app = FastAPI(title="mdConverter")

# In-memory job store: job_id -> job dict. It's lost when the server restarts.
jobs: dict[str, dict] = {}


def run_job(job_id: str, data: bytes, filename: str, content_type: str) -> None:
    """Runs in the background after the upload request has already returned."""
    job = jobs[job_id]
    job["status"] = "processing"

    def on_progress(percent: int | None) -> None:
        job["progress"] = percent

    try:
        with httpx.Client(headers={"X-API-Key": API_KEY}, timeout=60) as client:
            check_url = submit(client, data, filename, content_type)
            job["markdown"] = wait_for_result(client, check_url, on_progress)
        job["progress"] = 100
        job["status"] = "done"
    except Exception as exc:  # report any failure to the user instead of crashing silently
        job["status"] = "error"
        job["error"] = str(exc)


@app.post("/api/jobs")
async def create_job(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    if not API_KEY:
        raise HTTPException(500, "DATALAB_API_KEY is not set. Add it to .env")
    data = await file.read()
    if not data:
        raise HTTPException(400, "The uploaded file is empty")

    job_id = uuid.uuid4().hex
    jobs[job_id] = {
        "id": job_id,
        "filename": file.filename,
        "status": "queued",
        "progress": None,
        "error": None,
        "markdown": None,
    }
    background_tasks.add_task(
        run_job, job_id, data, file.filename or "upload", file.content_type or "application/octet-stream"
    )
    return {"job_id": job_id}


@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    job = jobs.get(job_id)
    if job is None:
        raise HTTPException(404, "No such job")
    return job


@app.get("/api/jobs/{job_id}/download")
def download(job_id: str):
    job = jobs.get(job_id)
    if job is None or job["status"] != "done":
        raise HTTPException(404, "No finished result for this job")
    name = Path(job["filename"] or "result").stem + ".md"
    return PlainTextResponse(
        job["markdown"],
        media_type="text/markdown",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


# Serve the frontend at / (mounted last so the /api routes take priority).
app.mount("/", StaticFiles(directory=FRONTEND_DIR, html=True), name="frontend")

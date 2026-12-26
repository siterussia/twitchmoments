import asyncio
import uuid
from pathlib import Path
from fastapi import FastAPI, UploadFile, File, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from .config import UPLOAD_DIR, OUTPUT_DIR, MAX_UPLOAD_MB, ALLOWED_EXTENSIONS
from .models import JobStatus
from .pipeline import process_video

app = FastAPI(title="Twitchmoments API", version="0.1.0")
jobs: dict[str, dict] = {}

async def run_job(job_id: str, source: Path):
    job = jobs[job_id]
    out_dir = OUTPUT_DIR / job_id
    out_dir.mkdir(parents=True, exist_ok=True)
    def progress(value: int, message: str):
        job["progress"] = value
        job["message"] = message
    try:
        job["status"] = "processing"
        clips = await asyncio.to_thread(process_video, source, out_dir, progress)
        job.update(status="completed", progress=100, message="Готово", clips=clips)
    except Exception as exc:
        job.update(status="failed", error=str(exc), message="Ошибка обработки")

@app.get("/api/health")
def health():
    return {"ok": True, "service": "twitchmoments", "version": "0.1.0"}

@app.post("/api/jobs")
async def create_job(background_tasks: BackgroundTasks, file: UploadFile = File(...)):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, "Поддерживаются MP4, MOV, MKV и WEBM.")
    job_id = uuid.uuid4().hex[:12]
    dest = UPLOAD_DIR / f"{job_id}{suffix}"
    size = 0
    try:
        with dest.open("wb") as buffer:
            while chunk := await file.read(1024 * 1024):
                size += len(chunk)
                if size > MAX_UPLOAD_MB * 1024 * 1024:
                    buffer.close()
                    dest.unlink(missing_ok=True)
                    raise HTTPException(413, f"Максимальный размер файла: {MAX_UPLOAD_MB} МБ.")
                buffer.write(chunk)
    finally:
        await file.close()
    jobs[job_id] = {"id": job_id, "filename": file.filename, "status": "queued",
                    "progress": 0, "message": "Файл принят", "clips": [], "error": None}
    background_tasks.add_task(run_job, job_id, dest)
    return jobs[job_id]

@app.get("/api/jobs/{job_id}")
def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Проект не найден.")
    return jobs[job_id]

@app.get("/api/jobs/{job_id}/clips")
def get_clips(job_id: str):
    if job_id not in jobs:
        raise HTTPException(404, "Проект не найден.")
    return {"clips": jobs[job_id]["clips"]}

@app.get("/media/{job_id}/{filename}")
def media(job_id: str, filename: str):
    path = (OUTPUT_DIR / job_id / filename).resolve()
    if not path.is_relative_to(OUTPUT_DIR.resolve()) or not path.is_file():
        raise HTTPException(404, "Файл не найден.")
    return FileResponse(path, media_type="video/mp4", filename=filename)

frontend_dir = Path(__file__).resolve().parents[2] / "frontend"
if not frontend_dir.exists():
    frontend_dir = Path(__file__).resolve().parents[1] / "frontend"
app.mount("/", StaticFiles(directory=str(frontend_dir), html=True), name="frontend")

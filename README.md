# Twitchmoments — cloud AI clipper (MVP scaffold)

Independent starter project for an automated Twitch highlight editor.

## What is included
- FastAPI backend with upload, job status, and clip listing endpoints.
- Background processing pipeline scaffold.
- FFmpeg-based video probing and vertical 9:16 rendering.
- Optional faster-whisper transcription integration.
- Automatic highlight candidate scoring using audio loudness peaks and scene changes.
- Browser UI for uploading a video and tracking processing status.
- Ad overlay configuration model and FFmpeg overlay hook.

## Important MVP limits
This is a runnable foundation, not a finished production service. The initial highlight detector uses measurable signals
(audio peaks and scene changes); it does not yet understand game context or streamer emotion semantically. A later model
can rank candidate segments using transcript + sampled frames. Twitch VODs should be imported only through authorized
means (for example, the creator's own VOD/download or an official/authorized integration). Do not bypass Twitch access
controls or download content without permission.

## Requirements
- Python 3.11+
- FFmpeg and ffprobe installed and available on PATH
- Optional: faster-whisper for local transcription
- For production: PostgreSQL, Redis/Celery or equivalent queue, S3-compatible object storage, authentication,
  rate limits, monitoring, and a GPU/CPU worker pool.

## Run locally
```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
Open `http://localhost:8000`. The backend serves the UI.

Set `TM_STORAGE_DIR` to change the storage location. Set `TM_MAX_UPLOAD_MB` to adjust upload size.

## Cloud deployment
Deploy the backend as a container on a service that supports long-running background workers and persistent/object storage.
Do not use a serverless request-only runtime for video transcoding. Split API and worker processes before public launch.

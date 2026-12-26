import json
import math
import re
import shutil
import subprocess
from pathlib import Path
from typing import Callable

def run(cmd: list[str]) -> str:
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout)[-2500:])
    return proc.stdout

def probe_duration(video: Path) -> float:
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", str(video)])
    return max(0.0, float(out.strip()))

def detect_audio_peaks(video: Path, duration: float) -> list[float]:
    # Parse one-second mean volume measurements. Loud moments are candidates,
    # not proof of a highlight; transcript/vision ranking is a later stage.
    cmd = ["ffmpeg", "-i", str(video), "-vn", "-af",
           "aresample=8000,astats=metadata=1:reset=1,ametadata=print:key=lavfi.astats.Overall.RMS_level",
           "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    text = proc.stderr
    vals = []
    for m in re.finditer(r"lavfi\.astats\.Overall\.RMS_level=(-?[\d.]+)", text):
        try:
            v = float(m.group(1))
            if math.isfinite(v) and v > -45:
                vals.append(v)
        except ValueError:
            pass
    if not vals:
        return []
    # Map sequential measurements to approximate time positions.
    stride = max(1.0, duration / max(1, len(vals)))
    candidates = [(i * stride, v) for i, v in enumerate(vals)]
    threshold = sorted(v for _, v in candidates)[int(0.85 * (len(candidates)-1))]
    return [t for t, v in candidates if v >= threshold]

def detect_scene_changes(video: Path) -> list[float]:
    # FFmpeg scene score metadata emitted by select filter.
    cmd = ["ffmpeg", "-i", str(video), "-vf",
           "select='gt(scene,0.35)',showinfo", "-an", "-f", "null", "-"]
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return [float(x) for x in re.findall(r"pts_time:([0-9.]+)", proc.stderr)]

def choose_segments(video: Path, duration: float) -> list[tuple[float, float]]:
    peaks = detect_audio_peaks(video, duration)
    scenes = detect_scene_changes(video)
    candidates = sorted(peaks + scenes)
    if not candidates and duration > 0:
        # Safe fallback: evenly spaced candidates; user can remove/edit later.
        candidates = [duration * p for p in (0.2, 0.5, 0.8)]
    segments = []
    for center in candidates:
        start = max(0.0, center - 18.0)
        end = min(duration, center + 22.0)
        if end - start < 8:
            continue
        if all(abs(start - old_start) > 24 for old_start, _ in segments):
            segments.append((start, end))
        if len(segments) >= 8:
            break
    return segments

def render_clip(source: Path, target: Path, start: float, end: float,
                subtitles: Path | None = None) -> None:
    # Crop to vertical 9:16, keeping center. Subtitle burn-in is added after
    # Whisper transcription is configured in the worker.
    filters = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920"
    if subtitles and subtitles.exists():
        escaped = str(subtitles).replace("\\", "\\\\").replace(":", "\\:")
        filters += f",subtitles='{escaped}'"
    run(["ffmpeg", "-y", "-ss", f"{start:.2f}", "-i", str(source),
         "-t", f"{end-start:.2f}", "-vf", filters, "-c:v", "libx264",
         "-preset", "veryfast", "-crf", "23", "-c:a", "aac", "-b:a", "160k",
         "-movflags", "+faststart", str(target)])

def process_video(source: Path, out_dir: Path, progress: Callable[[int, str], None]) -> list[str]:
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise RuntimeError("FFmpeg/ffprobe не найдены. Установите FFmpeg и добавьте его в PATH.")
    duration = probe_duration(source)
    if duration < 10:
        raise RuntimeError("Видео слишком короткое для автоматической нарезки.")
    progress(15, "Анализируем звук и смены сцен…")
    segments = choose_segments(source, duration)
    if not segments:
        raise RuntimeError("Не удалось найти подходящие фрагменты.")
    clips = []
    for i, (start, end) in enumerate(segments, 1):
        progress(20 + int(70 * i / len(segments)), f"Монтируем клип {i}/{len(segments)}…")
        target = out_dir / f"clip_{i:02d}.mp4"
        render_clip(source, target, start, end)
        clips.append(target.name)
    return clips

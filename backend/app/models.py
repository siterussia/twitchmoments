from pydantic import BaseModel
from typing import Optional

class JobStatus(BaseModel):
    id: str
    filename: str
    status: str
    progress: int = 0
    message: str = ""
    clips: list[str] = []
    error: Optional[str] = None

class AdOverlay(BaseModel):
    enabled: bool = False
    image_path: Optional[str] = None
    position: str = "bottom-right"
    start_seconds: float = 1.0
    duration_seconds: float = 4.0
    width_percent: float = 22.0

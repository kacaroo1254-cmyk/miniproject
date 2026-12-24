from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    root: Path = Path(__file__).resolve().parents[1]
    open_timeout_ms: int = 3000
    read_timeout_ms: int = 5000
    idle_seconds: float = 5.0
    log_seconds: float = 2.0
    recording_fps: int = 10

    def __post_init__(self) -> None:
        object.__setattr__(self, "root", self.root.resolve())

    @property
    def model_path(self) -> Path:
        return self.root / "yolo26n.pt"

    @property
    def log_path(self) -> Path:
        return self.root / "logs" / "detections.csv"

    @property
    def recording_directory(self) -> Path:
        return self.root / "recordings"


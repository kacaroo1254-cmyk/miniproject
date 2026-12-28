import json
import os
from dataclasses import asdict
from pathlib import Path
from tempfile import NamedTemporaryFile

from miniproject.domain.models.camera import Camera


class JsonCameraRepository:
    def __init__(self, path: Path) -> None:
        self._path = path

    def load(self) -> tuple[Camera, ...]:
        try:
            with self._path.open(encoding="utf-8") as file:
                rows = json.load(file)
        except FileNotFoundError:
            return ()
        if not isinstance(rows, list):
            raise ValueError("Expected a list of saved cameras")
        return tuple(Camera(**row) for row in rows)

    def save(self, cameras: tuple[Camera, ...]) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # Close before replacing on Windows. The temporary file shares the target volume.
        temporary = NamedTemporaryFile(mode="w", encoding="utf-8", dir=self._path.parent,
                                      delete=False)
        try:
            with temporary:
                json.dump([asdict(camera) for camera in cameras], temporary,
                          ensure_ascii=False, indent=2)
                temporary.flush()
                os.fsync(temporary.fileno())
            os.replace(temporary.name, self._path)
        finally:
            Path(temporary.name).unlink(missing_ok=True)

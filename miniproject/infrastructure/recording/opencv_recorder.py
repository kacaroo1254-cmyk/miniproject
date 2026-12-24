from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from time import monotonic

import cv2

from miniproject.domain.models.frame import Frame


class OpenCVRecorder:
    def __init__(self, directory: Path, camera_name: str, fps: int, *,
                 clock: Callable[[], float] = monotonic,
                 wall_clock: Callable[[], datetime] = datetime.now) -> None:
        self._directory = directory
        self._camera_name = camera_name
        self._fps = fps
        self._clock = clock
        self._wall_clock = wall_clock
        self._writer = None
        self._next_frame_at = 0.0
        self._file_name = ""

    def _open(self, frame: Frame) -> None:
        self._directory.mkdir(parents=True, exist_ok=True)
        stem = f"{self._camera_name}_{self._wall_clock():%H%M%S}"
        path = self._directory / f"{stem}.mp4"
        suffix = 1
        while path.exists():
            path = self._directory / f"{stem}_{suffix}.mp4"
            suffix += 1
        height, width = frame.shape[:2]
        writer = cv2.VideoWriter()
        self._writer = writer
        try:
            if not writer.open(str(path), cv2.VideoWriter_fourcc(*"mp4v"), self._fps, (width, height)):
                raise OSError("Video writer failed to open")
        except Exception:
            self.close()
            raise
        self._file_name = path.name

    def write(self, frame: Frame) -> str:
        now = self._clock()
        if self._writer is None:
            self._open(frame)
            self._next_frame_at = now
        if now - self._next_frame_at > 1:
            self._next_frame_at = now
        while now >= self._next_frame_at:
            self._writer.write(frame)
            self._next_frame_at += 1 / self._fps
        return self._file_name

    def close(self) -> None:
        writer, self._writer = self._writer, None
        if writer is not None:
            writer.release()

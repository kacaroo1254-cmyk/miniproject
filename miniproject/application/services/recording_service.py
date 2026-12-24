from dataclasses import replace
from threading import Lock

from miniproject.application.ports.recorder import Recorder
from miniproject.domain.models.camera import Camera
from miniproject.domain.models.frame import Frame
from miniproject.domain.models.recording import RecordingInfo


class RecordingService:
    """Expose recording state to HTTP while the worker owns writer operations."""

    def __init__(self, camera: Camera, recorder: Recorder) -> None:
        self._info = RecordingInfo(camera.camera_id, camera.name)
        self._recorder = recorder
        self._lock = Lock()

    def status(self) -> RecordingInfo:
        with self._lock:
            return self._info

    def set_enabled(self, enabled: bool) -> bool:
        with self._lock:
            self._info = replace(self._info, recording=enabled)
        return enabled

    def consume(self, frame: Frame) -> None:
        if self.status().recording:
            file_name = self._recorder.write(frame)
            with self._lock:
                self._info = replace(self._info, file=file_name)
        else:
            self._recorder.close()

    def close(self) -> None:
        self.set_enabled(False)
        self._recorder.close()

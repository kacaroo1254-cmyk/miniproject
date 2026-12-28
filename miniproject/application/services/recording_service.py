from collections.abc import Callable
from dataclasses import replace
from threading import Lock

from miniproject.application.ports.recorder import Recorder
from miniproject.domain.models.camera import Camera
from miniproject.domain.models.frame import Frame
from miniproject.domain.models.recording import RecordingInfo


class RecordingService:
    """Expose recording state to HTTP while the worker owns writer operations."""

    def __init__(self, camera: Camera, recorder: Recorder, *,
                 recorder_factory: Callable[[Camera], Recorder] | None = None) -> None:
        self._info = RecordingInfo(camera.camera_id, camera.name)
        self._camera = camera
        self._recording_camera = camera
        self._recorder_camera = camera
        self._recorder = recorder
        self._recorder_factory = recorder_factory
        self._lock = Lock()

    def status(self) -> RecordingInfo:
        with self._lock:
            return self._info

    def set_enabled(self, enabled: bool) -> bool:
        with self._lock:
            if enabled and not self._info.recording:
                # Pin the name at recording start, even if the first frame arrives later.
                self._recording_camera = self._camera
            self._info = replace(self._info, recording=enabled)
        return enabled

    def rename_camera(self, camera: Camera) -> None:
        with self._lock:
            self._camera = camera
            self._info = replace(self._info, camera_name=camera.name)

    def consume(self, frame: Frame) -> None:
        with self._lock:
            recording = self._info.recording
            camera = self._recording_camera
        if recording:
            if self._recorder_factory is not None and self._recorder_camera != camera:
                self._recorder.close()
                self._recorder = self._recorder_factory(camera)
                self._recorder_camera = camera
            file_name = self._recorder.write(frame)
            with self._lock:
                self._info = replace(self._info, file=file_name)
        else:
            self._recorder.close()

    def close(self) -> None:
        self.set_enabled(False)
        self._recorder.close()

import logging
from collections.abc import Callable, Iterator
from datetime import datetime
from threading import Condition, Thread
from time import monotonic

from miniproject.application.ports.frame_source import FrameSource
from miniproject.application.services.frame_pipeline import FramePipeline
from miniproject.application.services.recording_service import RecordingService
from miniproject.domain.models.camera import Camera
from miniproject.domain.models.connection_status import ConnectionState, ConnectionStatus
from miniproject.domain.models.recording import RecordingInfo


class StreamWorker:
    """Own a source and recorder and publish only the newest encoded frame."""

    def __init__(self, camera: Camera, source: FrameSource, recording: RecordingService,
                 pipeline: FramePipeline, idle_seconds: float, *,
                 clock: Callable[[], float] = monotonic,
                 wall_clock: Callable[[], datetime] = datetime.now) -> None:
        self.camera = camera
        self._source = source
        self._recording = recording
        self._pipeline = pipeline
        self._clock = clock
        self._wall_clock = wall_clock
        self._idle_seconds = idle_seconds
        self._condition = Condition()
        self._accepting = True
        self._viewers = 0
        self._last_active = clock()
        self._sequence = 0
        self._jpeg = b""
        self._status = ConnectionStatus(ConnectionState.CONNECTING, wall_clock())
        self._thread = Thread(target=self._run, name=f"camera-{camera.camera_id}", daemon=True)

    def start(self) -> None:
        self._thread.start()

    def join(self) -> None:
        self._thread.join()

    def stop(self) -> None:
        with self._condition:
            self._end(ConnectionState.STOPPED)

    def _end(self, state: ConnectionState, reason: str | None = None) -> None:
        if self._accepting:
            self._accepting = False
            self._status = ConnectionStatus(state, self._wall_clock(), reason)
            self._recording.set_enabled(False)
            self._condition.notify_all()

    @property
    def accepting(self) -> bool:
        with self._condition:
            return self._accepting

    def status(self) -> ConnectionStatus:
        with self._condition:
            return self._status

    def record_status(self) -> RecordingInfo:
        return self._recording.status()

    def rename_camera(self, camera: Camera) -> None:
        with self._condition:
            self.camera = camera
            self._recording.rename_camera(camera)

    def set_recording(self, enabled: bool) -> bool | None:
        with self._condition:
            if not self._accepting:
                return None
            self._last_active = self._clock()
            return self._recording.set_enabled(enabled)

    def _run(self) -> None:
        last_logged_at = None
        try:
            if not self._source.open():
                with self._condition:
                    self._end(ConnectionState.DISCONNECTED, "open_failed")
                return
            with self._condition:
                if not self._accepting:
                    return
                self._status = ConnectionStatus(ConnectionState.CONNECTED, self._wall_clock())
            while True:
                with self._condition:
                    if not self._accepting:
                        return
                    now = self._clock()
                    if self._viewers or self._recording.status().recording:
                        self._last_active = now
                    elif now - self._last_active > self._idle_seconds:
                        self._end(ConnectionState.IDLE)
                        return
                frame = self._source.read()
                if frame is None:
                    with self._condition:
                        self._end(ConnectionState.DISCONNECTED, "read_failed")
                    return
                with self._condition:
                    if not self._accepting:
                        return
                    camera = self.camera
                jpeg, last_logged_at = self._pipeline.process(
                    camera, frame, self._recording, last_logged_at
                )
                if jpeg is not None:
                    with self._condition:
                        if self._accepting:
                            self._jpeg = jpeg
                            self._sequence += 1
                            self._condition.notify_all()
        except Exception:
            logging.getLogger(__name__).error("Camera worker failed (%s)", self.camera.camera_id)
            with self._condition:
                self._end(ConnectionState.DISCONNECTED, "worker_failed")
        finally:
            for close in (self._source.close, self._recording.close):
                try:
                    close()
                except Exception:
                    logging.getLogger(__name__).error("Camera resource cleanup failed (%s)", self.camera.camera_id)
            # 카메라 worker가 종료되었으므로
            # 이전 연결에서 관리하던 이벤트 로그 상태를 초기화한다.
            #
            # 재연결 시 이전 후보 상태의 시작 시간이 남아서
            # 잘못된 안정화 판정이 발생하는 것을 방지한다.
            self._pipeline.reset_event_logging(
                self.camera.camera_id
            )
            self.stop()

    def watch(self) -> Iterator[bytes]:
        """Yield JPEGs to a subscriber without blocking other viewers."""
        with self._condition:
            self._viewers += 1
        seen = 0
        try:
            while True:
                with self._condition:
                    self._condition.wait_for(lambda: self._sequence != seen or not self._accepting)
                    if self._sequence == seen:
                        return
                    seen = self._sequence
                    jpeg = self._jpeg
                yield jpeg
        finally:
            with self._condition:
                self._viewers -= 1
                self._last_active = self._clock()

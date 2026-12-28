from collections.abc import Callable
from datetime import datetime
from threading import Lock

from miniproject.application.services.camera_registry import CameraRegistry
from miniproject.application.services.stream_worker import StreamWorker
from miniproject.domain.models.camera import Camera
from miniproject.domain.models.connection_status import ConnectionState, ConnectionStatus
from miniproject.domain.models.recording import RecordingInfo


class StreamService:
    """Coordinate metadata changes and enforce one capture owner per camera."""

    def __init__(self, registry: CameraRegistry, worker_factory: Callable[[Camera], StreamWorker],
                 *, wall_clock: Callable[[], datetime] = datetime.now) -> None:
        self._registry = registry
        self._factory = worker_factory
        self._wall_clock = wall_clock
        self._workers: dict[str, StreamWorker] = {}
        self._registered_at = {
            camera.camera_id: self._wall_clock() for camera in registry.snapshot()
        }
        self._retired: dict[str, StreamWorker] = {}
        self._closed = False
        self._lock = Lock()

    def add(self, name: str, address: str) -> Camera:
        with self._lock:
            previous = self._registry.by_name(name)
            camera = self._registry.add(name, address)
            self._registered_at.setdefault(camera.camera_id, self._wall_clock())
            if previous is not None and previous.address != camera.address:
                worker = self._workers.get(camera.camera_id)
                if worker is not None:
                    worker.stop()
            return camera

    def remove(self, name: str) -> bool:
        with self._lock:
            camera = self._registry.remove(name)
            if camera is None:
                return False
            self._registered_at.pop(camera.camera_id, None)
            worker = self._workers.pop(camera.camera_id, None)
            if worker is None:
                return True
            worker.stop()
            self._retired[name] = worker

        # A concurrent registration may complete, but its worker waits for release.
        worker.join()
        with self._lock:
            if self._retired.get(name) is worker:
                del self._retired[name]
        return True

    def rename_camera(self, camera_id: str, name: str) -> Camera | None:
        with self._lock:
            camera = self._registry.rename(camera_id, name)
            if camera is not None:
                worker = self._workers.get(camera_id)
                if worker is not None and worker.camera.address == camera.address:
                    worker.rename_camera(camera)
            return camera

    def _acquire(
            self,
            name: str | None,
            recording: bool | None,
            *,
            camera_id: str | None = None,
    ) -> StreamWorker | None:
        while True:
            with self._lock:
                if camera_id is not None:
                    camera = self._registry.by_id(camera_id)
                else:
                    camera = self._registry.by_name(name) if name is not None else None

                if camera is None or self._closed:
                    return None

                name = camera.name
                previous = self._retired.get(name) or self._workers.get(camera.camera_id)

                if previous is None:
                    worker = self._factory(camera)
                    if recording is not None:
                        worker.set_recording(recording)
                    worker.start()
                    self._workers[camera.camera_id] = worker
                    return worker
                if previous.accepting:
                    if recording is None or previous.set_recording(recording) is not None:
                        return previous

            previous.join()
            with self._lock:
                if self._retired.get(name) is previous:
                    del self._retired[name]
                if self._workers.get(camera.camera_id) is previous:
                    # Leave the previous status visible until the replacement starts.
                    current = (
                        self._registry.by_id(camera_id)
                        if camera_id is not None
                        else self._registry.by_name(name)
                    )
                    if current is not None and current.camera_id == camera.camera_id and not self._closed:
                        worker = self._factory(current)
                        if recording is not None:
                            worker.set_recording(recording)
                        worker.start()
                        self._workers[current.camera_id] = worker
                        return worker

    def open_stream(self, name: str) -> StreamWorker | None:
        return self._acquire(name, None)

    def reconnect(self, camera_id: str) -> bool:
        """카메라 ID로 수동 재연결을 요청하고 접수 여부를 반환합니다."""
        return self._acquire(None, None, camera_id=camera_id) is not None

    def set_recording(self, name: str, enabled: bool) -> bool | None:
        return enabled if self._acquire(name, enabled) is not None else None

    def record_statuses(self) -> dict[str, RecordingInfo]:
        with self._lock:
            result = {}
            for camera in self._registry.snapshot():
                worker = self._workers.get(camera.camera_id)
                if worker is None or worker.camera.address != camera.address:
                    result[camera.name] = RecordingInfo(camera.camera_id, camera.name)
                else:
                    result[camera.name] = worker.record_status()
            return result

    def connection_status(self, camera_id: str) -> ConnectionStatus | None:
        with self._lock:
            camera = self._registry.by_id(camera_id)
            if camera is None:
                return None
            worker = self._workers.get(camera_id)
            if worker is not None and worker.camera.address == camera.address:
                return worker.status()
            return ConnectionStatus(ConnectionState.REGISTERED, self._registered_at[camera_id])

    def close(self) -> None:
        with self._lock:
            self._closed = True
            workers = (*self._workers.values(), *self._retired.values())
            for worker in workers:
                worker.stop()
        for worker in workers:
            worker.join()

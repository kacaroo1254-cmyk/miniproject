from dataclasses import replace
from threading import Lock
from uuid import uuid4

from miniproject.domain.models.camera import Camera
from miniproject.domain.policies.camera_validation import validate_camera


class CameraRegistry:
    """Manage camera metadata and its legacy name index."""

    def __init__(self) -> None:
        self._cameras: dict[str, Camera] = {}
        self._ids_by_name: dict[str, str] = {}
        self._lock = Lock()

    def snapshot(self) -> tuple[Camera, ...]:
        with self._lock:
            return tuple(self._cameras.values())

    def by_id(self, camera_id: str) -> Camera | None:
        with self._lock:
            return self._cameras.get(camera_id)

    def by_name(self, name: str) -> Camera | None:
        with self._lock:
            camera_id = self._ids_by_name.get(name)
            return self._cameras.get(camera_id) if camera_id is not None else None

    def add(self, name: str, address: str) -> Camera:
        address = validate_camera(name, address)
        with self._lock:
            camera_id = self._ids_by_name.get(name)
            if camera_id is None:
                camera_id = uuid4().hex
                self._ids_by_name[name] = camera_id
                camera = Camera(camera_id, name, address)
            else:
                camera = replace(self._cameras[camera_id], address=address)
            self._cameras[camera_id] = camera
            return camera

    def remove(self, name: str) -> Camera | None:
        with self._lock:
            camera_id = self._ids_by_name.pop(name, None)
            return self._cameras.pop(camera_id) if camera_id is not None else None


from dataclasses import replace
from threading import Lock
from typing import Protocol
from uuid import uuid4

from miniproject.domain.models.camera import Camera
from miniproject.domain.policies.camera_validation import validate_camera, validate_camera_name


class CameraNameConflict(Exception):
    """Another registered camera owns the requested name."""


class CameraStorageError(Exception):
    """The new registry could not be saved."""


class CameraRepository(Protocol):
    def load(self) -> tuple[Camera, ...]: ...
    def save(self, cameras: tuple[Camera, ...]) -> None: ...


class CameraRegistry:
    """Manage camera metadata and its legacy name index."""

    def __init__(self, repository: CameraRepository | None = None) -> None:
        self._repository = repository
        cameras = repository.load() if repository is not None else ()
        for camera in cameras:
            validate_camera(camera.name, camera.address)
        self._cameras = {camera.camera_id: camera for camera in cameras}
        self._ids_by_name = {camera.name: camera.camera_id for camera in cameras}
        if len(self._cameras) != len(cameras) or len(self._ids_by_name) != len(cameras):
            raise ValueError("Duplicate camera IDs or names in saved registry")
        self._lock = Lock()

    def _commit(self, cameras: dict[str, Camera]) -> None:
        """Publish both indexes only after the new snapshot is on disk."""
        if self._repository is not None:
            try:
                self._repository.save(tuple(cameras.values()))
            except OSError as error:
                raise CameraStorageError from error
        self._cameras = cameras
        self._ids_by_name = {camera.name: camera.camera_id for camera in cameras.values()}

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
                camera = Camera(camera_id, name, address)
            else:
                camera = replace(self._cameras[camera_id], address=address)
            self._commit({**self._cameras, camera_id: camera})
            return camera

    def rename(self, camera_id: str, name: str) -> Camera | None:
        with self._lock:
            camera = self._cameras.get(camera_id)
            if camera is None:
                return None
            validate_camera_name(name)
            if name == camera.name:
                return camera
            if name in self._ids_by_name:
                raise CameraNameConflict
            renamed = replace(camera, name=name)
            self._commit({**self._cameras, camera_id: renamed})
            return renamed

    def remove(self, name: str) -> Camera | None:
        with self._lock:
            camera_id = self._ids_by_name.get(name)
            if camera_id is None:
                return None
            cameras = self._cameras.copy()
            removed = cameras.pop(camera_id)
            self._commit(cameras)
            return removed

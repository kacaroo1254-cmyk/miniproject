from collections.abc import Callable

from miniproject.application.services.camera_query_service import CameraQueryService
from miniproject.application.services.camera_registry import CameraNameConflict as CameraNameConflict
from miniproject.domain.models.camera import Camera
from miniproject.domain.policies.camera_validation import validate_camera_name


class CameraRenameUnavailable(Exception):
    """The shared camera coordinator does not support renaming yet."""


class CameraRenameService:
    def __init__(self, queries: CameraQueryService,
                 rename_camera: Callable[[str, str], Camera | None] | None) -> None:
        self._queries = queries
        self._rename_camera = rename_camera

    @property
    def available(self) -> bool:
        return self._rename_camera is not None

    def targets(self) -> tuple[Camera, ...]:
        return tuple(sorted(self._queries.snapshot(), key=lambda camera: camera.name))

    def rename(self, camera_id: str, new_name: object) -> Camera | None:
        """Validate input before the shared coordinator renames by ID atomically.

        The coordinator returns None for an unknown ID and raises
        CameraNameConflict when another camera already owns the name.
        """
        name = new_name.strip() if isinstance(new_name, str) else ""
        validate_camera_name(name)
        if self._rename_camera is None:
            if self._queries.by_id(camera_id) is None:
                return None
            raise CameraRenameUnavailable
        return self._rename_camera(camera_id, name)

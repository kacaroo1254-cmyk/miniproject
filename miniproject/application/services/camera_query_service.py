from miniproject.application.services.camera_registry import CameraRegistry
from miniproject.domain.models.camera import Camera


class CameraQueryService:
    def __init__(self, registry: CameraRegistry) -> None:
        self._registry = registry

    def names(self) -> list[str]:
        return sorted(camera.name for camera in self._registry.snapshot())

    def snapshot(self) -> tuple[Camera, ...]:
        return self._registry.snapshot()

    def by_id(self, camera_id: str) -> Camera | None:
        return self._registry.by_id(camera_id)


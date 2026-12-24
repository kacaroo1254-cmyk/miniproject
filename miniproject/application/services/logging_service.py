from collections import Counter
from collections.abc import Callable
from datetime import datetime

from miniproject.application.ports.log_repository import LogRepository
from miniproject.domain.models.camera import Camera
from miniproject.domain.models.detection import Detection
from miniproject.domain.policies.logging_policy import should_log


class LoggingService:
    def __init__(self, repository: LogRepository, interval: float, clock: Callable[[], float],
                 wall_clock: Callable[[], datetime]) -> None:
        self._repository = repository
        self._interval = interval
        self._clock = clock
        self._wall_clock = wall_clock

    def observe(self, camera: Camera, detections: tuple[Detection, ...],
                last_logged_at: float | None) -> float | None:
        now = self._clock()
        if not should_log(now, last_logged_at, self._interval):
            return last_logged_at
        self._repository.append(self._wall_clock(), camera.name, Counter(item.label for item in detections))
        return now

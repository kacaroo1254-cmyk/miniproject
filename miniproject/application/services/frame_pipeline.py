from collections.abc import Callable

from miniproject.application.ports.detector import Detector
from miniproject.application.services.logging_service import LoggingService
from miniproject.application.services.recording_service import RecordingService
from miniproject.domain.models.camera import Camera
from miniproject.domain.models.detection import Detection
from miniproject.domain.models.frame import Frame

Renderer = Callable[[Frame, tuple[Detection, ...]], Frame]
Encoder = Callable[[Frame], bytes | None]


class FramePipeline:
    def __init__(self, detector: Detector, renderer: Renderer, encoder: Encoder,
                 logging: LoggingService) -> None:
        self._detector = detector
        self._render = renderer
        self._encode = encoder
        self._logging = logging

    def process(self, camera: Camera, frame: Frame, recording: RecordingService,
                last_logged_at: float | None) -> tuple[bytes | None, float | None]:
        recording.consume(frame)
        detections = self._detector.detect(frame)
        last_logged_at = self._logging.observe(camera, detections, last_logged_at)
        preview = self._render(frame, detections)
        return self._encode(preview), last_logged_at

from collections.abc import Callable
from datetime import datetime
from time import monotonic

from flask import Flask

from miniproject.application.ports.detector import Detector
from miniproject.application.ports.frame_source import FrameSource
from miniproject.application.ports.log_repository import LogRepository
from miniproject.application.ports.recorder import Recorder
from miniproject.application.services.camera_query_service import CameraQueryService
from miniproject.application.services.camera_registry import CameraRegistry
from miniproject.application.services.frame_pipeline import Encoder, FramePipeline, Renderer
from miniproject.application.services.logging_service import LoggingService
from miniproject.application.services.recording_service import RecordingService
from miniproject.application.services.stream_service import StreamService
from miniproject.application.services.stream_worker import StreamWorker
from miniproject.config import Settings
from miniproject.domain.models.camera import Camera
from miniproject.web.routes.cameras import create_cameras
from miniproject.web.routes.home import home
from miniproject.web.routes.recordings import create_recordings
from miniproject.web.routes.streams import create_streams
from miniproject.application.services.playback_service import PlaybackService
from miniproject.web.routes.playback import create_playback


def create_app(
    settings: Settings | None = None,
    *,
    source_factory: Callable[[Camera], FrameSource] | None = None,
    recorder_factory: Callable[[Camera], Recorder] | None = None,
    detector: Detector | None = None,
    renderer: Renderer | None = None,
    encoder: Encoder | None = None,
    log_repository: LogRepository | None = None,
    clock: Callable[[], float] = monotonic,
    wall_clock: Callable[[], datetime] = datetime.now,
) -> Flask:
    """Compose one independent camera service and shared model per Flask app."""
    settings = settings if settings is not None else Settings()
    if source_factory is None:
        from miniproject.infrastructure.camera.opencv_frame_source import OpenCVFrameSource

        def source_factory(camera: Camera) -> FrameSource:
            return OpenCVFrameSource(camera.stream_url, settings.open_timeout_ms, settings.read_timeout_ms)

    if recorder_factory is None:
        from miniproject.infrastructure.recording.opencv_recorder import OpenCVRecorder

        def recorder_factory(camera: Camera) -> Recorder:
            return OpenCVRecorder(settings.recording_directory, camera.name, settings.recording_fps,
                                  clock=clock, wall_clock=wall_clock)

    if detector is None:
        from miniproject.infrastructure.detection.yolo_detector import YoloDetector

        detector = YoloDetector(settings.model_path)

    if renderer is None:
        from miniproject.infrastructure.detection.detection_renderer import render_detections

        renderer = render_detections

    if encoder is None:
        from miniproject.infrastructure.streaming.jpeg_encoder import encode_jpeg

        encoder = encode_jpeg

    if log_repository is None:
        from miniproject.infrastructure.persistence.csv_log_repository import CsvLogRepository

        log_repository = CsvLogRepository(settings.log_path)

    registry = CameraRegistry()
    queries = CameraQueryService(registry)
    logging_service = LoggingService(log_repository, settings.log_seconds, clock, wall_clock)
    pipeline = FramePipeline(detector, renderer, encoder, logging_service)

    def make_worker(camera: Camera) -> StreamWorker:
        recording = RecordingService(camera, recorder_factory(camera))
        return StreamWorker(camera, source_factory(camera), recording, pipeline, settings.idle_seconds,
                            clock=clock, wall_clock=wall_clock)

    streams = StreamService(registry, make_worker, wall_clock=wall_clock)
    playback = PlaybackService(settings.recording_directory)
    app = Flask(__name__, template_folder="web/templates", static_folder="web/static", static_url_path="/static")
    app.extensions["camera_streams"] = streams
    app.extensions["camera_queries"] = queries
    app.extensions["playback_service"] = playback
    for routes in (home,
                   create_cameras(queries, streams),
                   create_recordings(streams),
                   create_streams(streams),
                   create_playback(playback),
     ):
        app.register_blueprint(routes)
    return app

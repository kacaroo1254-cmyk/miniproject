from collections.abc import Callable
from datetime import datetime
from os import getenv
from pathlib import Path
from time import monotonic
from miniproject.capture_setup import register_capture_features

from flask import Flask
from miniproject.application.services.event_logging_service import (
    EventLoggingService,
    EventLogRepository
)
from miniproject.application.ports.detector import Detector
from miniproject.application.ports.frame_source import FrameSource
from miniproject.application.ports.log_repository import LogRepository
from miniproject.application.ports.recorder import Recorder
from miniproject.application.services.camera_query_service import CameraQueryService
from miniproject.application.services.camera_registry import CameraRegistry
from miniproject.application.services.camera_rename_service import CameraRenameService
from miniproject.application.services.detection_capture_service import (
    DetectionCaptureService
)
from miniproject.application.services.frame_pipeline import Encoder, FramePipeline, Renderer
from miniproject.application.services.logging_service import LoggingService
from miniproject.application.services.recording_service import RecordingService
from miniproject.application.services.stream_service import StreamService
from miniproject.application.services.stream_worker import StreamWorker
from miniproject.config import Settings
from miniproject.domain.models.camera import Camera
from miniproject.web.routes.camera_rename import create_camera_rename
from miniproject.web.routes.cameras import create_cameras
from miniproject.web.routes.home import home
from miniproject.web.routes.recordings import create_recordings
from miniproject.web.routes.streams import create_streams
from miniproject.application.services.playback_service import PlaybackService
from miniproject.web.routes.playback import create_playback
from miniproject.application.services.monitoring_service import MonitoringService
from miniproject.web.monitoring import create_monitoring

def create_app(
    settings: Settings | None = None,
    *,
    source_factory: Callable[[Camera], FrameSource] | None = None,
    recorder_factory: Callable[[Camera], Recorder] | None = None,
    detector: Detector | None = None,
    renderer: Renderer | None = None,
    encoder: Encoder | None = None,
    log_repository: LogRepository | None = None,
    # 신규 이벤트 로그 저장소 의존성 주입
    event_log_repository: EventLogRepository | None = None,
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
        from miniproject.infrastructure.recording.converting_recorder import ConvertingRecorder
        from miniproject.infrastructure.recording.opencv_recorder import OpenCVRecorder
        from miniproject.infrastructure.recording.video_converter import VideoConverter

        converter = VideoConverter()

        def recorder_factory(camera: Camera) -> Recorder:
            recorder = OpenCVRecorder(settings.recording_directory, camera.name, settings.recording_fps,
                                      clock=clock, wall_clock=wall_clock)
            return ConvertingRecorder(recorder, converter, settings.recording_directory)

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

    # ====================================================
    # 조건별 이벤트 로그 저장소 생성
    # ====================================================

    # 외부에서 이벤트 로그 저장소가 전달되지 않았다면
    # 기본 CSV 이벤트 로그 저장소를 생성한다.
    if event_log_repository is None:
        from miniproject.infrastructure.persistence.csv_event_log_repository import (
            CsvEventLogRepository
        )

        event_log_repository = CsvEventLogRepository(
            settings.event_log_directory
        )

    from miniproject.infrastructure.persistence.json_camera_repository import JsonCameraRepository

    registry = CameraRegistry(JsonCameraRepository(settings.camera_registry_path))
    queries = CameraQueryService(registry)
    # ====================================================
    # 기존 주기적 통계 로그 서비스 생성
    # ====================================================

    logging_service = LoggingService(
        log_repository,
        settings.log_seconds,
        clock,
        wall_clock
    )

    # ====================================================
    # 신규 조건별 이벤트 로그 서비스 생성
    # ====================================================

    event_logging_service = EventLoggingService(
        repository=event_log_repository,
        target_classes=dict(settings.event_target_classes),
        stable_seconds=settings.event_stable_seconds,
        clock=clock,
        wall_clock=wall_clock
    )

    # 탐지 사진 저장 경로 설정
    capture_directory = getenv("MINIPROJECT_CAPTURE_DIR")
    snapshot_directory = (
        Path(capture_directory)
        if capture_directory
        else settings.snapshot_directory
    )
    photo_csv = (
        snapshot_directory.parent / "detection_photos.csv"
        if capture_directory
        else settings.photo_csv_path
    )

    # 탐지 사진 저장 서비스 생성
    capture_service = DetectionCaptureService(
        save_directory=snapshot_directory,
        interval=2.0,
        csv_path=photo_csv
    )

    # ====================================================
    # 영상 처리 파이프라인 객체 생성
    # ====================================================

    # 기존 주기적 로그 서비스와 신규 조건별 이벤트 로그를
    # 동일한 영상 처리 파이프라인에 주입한다.
    pipeline = FramePipeline(
        detector,
        renderer,
        encoder,
        logging_service,
        event_logging=event_logging_service,
        capture_service=capture_service
    )

    def make_worker(camera: Camera) -> StreamWorker:
        recording = RecordingService(camera, recorder_factory(camera), recorder_factory=recorder_factory)
        return StreamWorker(camera, source_factory(camera), recording, pipeline, settings.idle_seconds,
                            clock=clock, wall_clock=wall_clock)

    streams = StreamService(registry, make_worker, wall_clock=wall_clock)
    rename_service = CameraRenameService(queries, streams.rename_camera)
    monitoring = MonitoringService(queries, streams)

    # 녹화 영상 재생 서비스 생성
    playback = PlaybackService(settings.recording_directory)

    app = Flask(__name__, template_folder="web/templates", static_folder="web/static", static_url_path="/static")
    app.extensions["camera_streams"] = streams
    app.extensions["camera_queries"] = queries
    app.extensions["playback_service"] = playback
    for routes in (
            home,
            create_cameras(queries, streams),
            create_camera_rename(rename_service),
            create_recordings(streams),
            create_streams(streams),
            create_monitoring(monitoring),
            create_playback(playback, streams),
    ):
        app.register_blueprint(routes)

    # ====================================================
    # 탐지 사진 검색 기능 등록
    # ====================================================

    register_capture_features(
        app=app,
        snapshot_directory=snapshot_directory,
        photo_csv=photo_csv
    )

    return app

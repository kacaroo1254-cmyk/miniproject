"""
영상 프레임 처리 파이프라인 모듈.

카메라로부터 전달받은 프레임을 대상으로 녹화, 객체 탐지,
주기적 통계 로그, 조건별 이벤트 로그, 영상 렌더링,
JPEG 인코딩을 순차적으로 수행한다.
"""

from collections.abc import Callable

from miniproject.application.ports.detector import Detector

from miniproject.application.services.logging_service import (
    LoggingService
)

from miniproject.application.services.event_logging_service import (
    EventLoggingService
)

from miniproject.application.services.recording_service import (
    RecordingService
)

from miniproject.domain.models.camera import Camera
from miniproject.domain.models.detection import Detection
from miniproject.domain.models.frame import Frame


Renderer = Callable[[Frame, tuple[Detection, ...]], Frame]
Encoder = Callable[[Frame], bytes | None]


class FramePipeline:
    """
    하나의 영상 프레임에 대한 처리 과정을 관리하는 클래스.

    객체 탐지, 녹화, 로그 처리, 영상 렌더링 등의 기능을
    직접 구현하지 않고 외부에서 전달받은 객체를 이용한다.
    """

    def __init__(
        self,
        detector: Detector,
        renderer: Renderer,
        encoder: Encoder,
        logging: LoggingService,
        event_logging: EventLoggingService | None = None
    ) -> None:
        """
        영상 처리 파이프라인을 초기화한다.

        Args:
            detector:
                객체 탐지기.

            renderer:
                객체 탐지 결과를 프레임에 표시하는 함수.

            encoder:
                프레임을 JPEG 데이터로 변환하는 함수.

            logging:
                기존 주기적 탐지 로그 서비스.

            event_logging:
                조건별 이벤트 로그 서비스.
                None인 경우 이벤트 로그를 사용하지 않는다.
        """

        # 객체 탐지기
        self._detector = detector

        # 탐지 결과 표시 함수
        self._render = renderer

        # JPEG 인코딩 함수
        self._encode = encoder

        # 기존 주기적 로그 서비스
        self._logging = logging

        # 신규 조건별 이벤트 로그 서비스
        self._event_logging = event_logging

    def process(
        self,
        camera: Camera,
        frame: Frame,
        recording: RecordingService,
        last_logged_at: float | None
    ) -> tuple[bytes | None, float | None]:
        """
        하나의 정상 영상 프레임을 처리한다.

        Args:
            camera:
                현재 프레임을 전달한 카메라 정보.

            frame:
                처리할 영상 프레임.

            recording:
                영상 녹화 서비스.

            last_logged_at:
                기존 주기적 통계 로그의 마지막 저장 시간.

        Returns:
            tuple[bytes | None, float | None]:
                JPEG 인코딩 결과와 갱신된 마지막 로그 기록 시간.
        """

        # ====================================================
        # 1. 영상 녹화
        # ====================================================

        # 녹화가 활성화된 경우 원본 프레임을 저장한다.
        recording.consume(frame)

        # ====================================================
        # 2. 객체 탐지
        # ====================================================

        # 하나의 프레임에 대해 객체 탐지를 한 번 수행한다.
        detections = self._detector.detect(frame)

        # ====================================================
        # 3. 기존 주기적 로그 처리
        # ====================================================

        last_logged_at = self._logging.observe(
            camera,
            detections,
            last_logged_at
        )

        # ====================================================
        # 4. 조건별 이벤트 로그 처리
        # ====================================================

        # 이벤트 로그 서비스가 주입된 경우
        # 기존 객체 탐지 결과를 그대로 전달한다.
        #
        # 이벤트 기록을 위해 YOLO 추론을 다시 수행하지 않는다.
        if self._event_logging is not None:

            self._event_logging.observe(
                camera,
                detections
            )

        # ====================================================
        # 5. 탐지 결과 시각화
        # ====================================================

        preview = self._render(frame, detections)

        # ====================================================
        # 6. JPEG 인코딩 및 반환
        # ====================================================

        return self._encode(preview), last_logged_at

    def reset_event_logging(self, camera_id: str) -> None:
        """
        특정 카메라의 이벤트 로그 상태를 초기화한다.

        카메라 worker의 실행이 종료된 후 호출하여
        이전 연결에서 관리하던 확정 상태와 후보 상태를 제거한다.

        Args:
            camera_id:
                상태를 초기화할 카메라 고유 식별자.
        """

        if self._event_logging is not None:
            self._event_logging.reset(camera_id)
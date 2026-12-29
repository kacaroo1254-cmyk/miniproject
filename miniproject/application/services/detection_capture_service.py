"""
[탐지 사진 저장 서비스]

담당 기능:
    1. YOLO로 객체가 탐지된 경우에만 사진을 저장한다.
    2. 카메라별로 일정한 시간 간격을 두고 사진을 저장한다.
    3. 사진 파일명의 중복을 방지한다.
    4. 여러 카메라의 동시 저장 요청을 안전하게 처리한다.

연동 파일:
    frame_pipeline.py

저장 방식:
    FramePipeline에서 변환한 JPEG 데이터를 전달받아
    이미지 파일로 저장한다.
"""
from collections import Counter

# 탐지 사진 CSV 저장소
from miniproject.infrastructure.persistence.photo_repository import (
    PhotoRepository
)
from pathlib import Path       # 파일 및 폴더 경로 관리
from datetime import datetime  # 현재 날짜 및 시간 확인
from time import monotonic     # 경과 시간 측정
from threading import Lock     # 스레드 동시 접근 제어
from uuid import uuid4         # 고유 식별자 생성

# 기존 프로젝트의 공통 데이터 모델 사용
from miniproject.domain.models.camera import Camera
from miniproject.domain.models.detection import Detection


class DetectionCaptureService:
    """객체 탐지 결과를 기반으로 사진 저장을 담당하는 클래스."""

    def __init__(self, save_directory: Path,
                 interval: float = 2.0,
                 csv_path: Path | None = None) -> None:
        """
        사진 저장 서비스 초기화.

        Args:
            save_directory: 사진이 저장될 폴더 경로
            interval: 카메라별 최소 사진 저장 간격(초)
            csv_path: 탐지 사진 메타데이터 CSV 경로
        """

        self._save_directory = save_directory  # 사진 저장 경로
        self._interval = interval              # 사진 저장 간격

        # 카메라 ID별 마지막 사진 저장 시각을 관리하는 딕셔너리
        # Key: 카메라 ID
        # Value: 마지막 저장 시각(monotonic 기준)
        self._last_saved = {}

        # 여러 카메라가 동시에 저장 기능에 접근할 때
        # 저장 시각 확인 및 파일 저장 작업을 보호하기 위한 잠금 객체
        self._lock = Lock()

        # 사진 저장 폴더가 없으면 생성한다.
        # parents=True: 상위 폴더가 없다면 함께 생성
        # exist_ok=True: 이미 폴더가 존재해도 오류를 발생시키지 않음
        self._save_directory.mkdir(
            parents=True, exist_ok=True
        )
        # 탐지 사진 정보를 기록할 전용 CSV 저장소 생성
        # 기존 로그 파일과 분리하여 관리한다.
        self._photo_repository = PhotoRepository(
            csv_path if csv_path is not None
            else self._save_directory.parent / "detection_photos.csv"
        )

    def capture(self, camera: Camera,
                detections: tuple[Detection, ...],
                jpeg: bytes | None) -> str | None:
        """
        객체가 탐지된 JPEG 이미지를 파일로 저장한다.

        Args:
            camera: 현재 영상을 처리 중인 카메라 객체
            detections: YOLO 객체 탐지 결과 목록(튜플)
            jpeg: 탐지 박스가 표시된 JPEG 이미지의 바이트 데이터

        Returns:
            str: 정상적으로 저장된 사진의 파일명
            None: 탐지 결과가 없거나 저장 조건을 충족하지 않은 경우

        Raises:
            OSError: 파일 저장 과정에서 입출력 오류가 발생한 경우
        """

        # 1. 사진 저장 대상 확인
        # 탐지된 객체가 없거나 JPEG 데이터가 없으면 저장하지 않는다.
        if not detections or not jpeg:
            return None

        # 2. 현재 단조 시계 값 확인
        # 실제 날짜 및 시간이 아닌 경과 시간 측정에 사용한다.
        # 시스템 시간이 변경되어도 저장 간격에 영향을 받지 않는다.
        now = monotonic()

        # 여러 스레드가 동시에 접근할 경우
        # 한 번에 하나의 스레드만 아래 저장 작업을 수행한다.
        with self._lock:

            # 3. 카메라별 마지막 사진 저장 시각 조회
            # 카메라 이름이 아닌 카메라 ID를 사용하여
            # 카메라별 저장 주기를 독립적으로 관리한다.
            last_saved = self._last_saved.get(camera.camera_id)

            # 4. 사진 저장 간격 확인
            # 처음 탐지된 경우에는 바로 저장한다.
            # 이전 사진이 저장된 경우 지정된 간격을 확인한다.
            if last_saved is not None:
                if now - last_saved < self._interval:
                    return None

            # 5. 사진 파일명에 사용할 날짜 및 시간 생성
            # 예: 20261224_153000
            # 사진 파일명과 CSV 기록에 동일한 저장 시각을 사용한다.
            saved_at = datetime.now()

            timestamp = saved_at.strftime(
                "%Y%m%d_%H%M%S"
            )

            # 6. 중복되지 않는 사진 파일명 생성
            # 카메라 ID + 저장 시각 + UUID + 확장자
            # UUID를 추가하여 파일명 충돌 및 덮어쓰기를 방지한다.
            filename = (
                f"{camera.camera_id}_{timestamp}_{uuid4().hex}.jpg"
            )

            # 7. 사진이 실제로 저장될 전체 경로 생성
            photo_path = self._save_directory / filename

            # 탐지된 객체의 종류별 개수를 집계한다.
            counts = Counter(
                detection.label for detection in detections
            )

            try:
                # JPEG 이미지 저장
                photo_path.write_bytes(jpeg)

                # 사진 저장 성공 후 CSV에 탐지 정보 기록
                self._photo_repository.append_photo(
                    timestamp=saved_at,
                    camera_id=camera.camera_id,
                    camera_name=camera.name,
                    counts=counts,
                    filename=filename
                )

            except OSError:
                # 사진 저장 또는 CSV 기록 실패 시
                # 검색할 수 없는 사진이 남지 않도록 정리한다.
                try:
                    photo_path.unlink(missing_ok=True)
                except OSError:
                    pass

                # 발생한 오류는 FramePipeline에서 처리하도록 전달한다.
                raise

            # 9. 카메라별 마지막 저장 시각 갱신
            # 사진 저장이 성공한 경우에만 갱신한다.
            self._last_saved[camera.camera_id] = now

            # 10. 저장된 사진의 파일명 반환
            # 추후 CSV 메타데이터 기록에 활용할 수 있다.
            return filename
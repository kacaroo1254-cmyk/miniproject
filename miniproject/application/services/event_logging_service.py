"""
조건별 이벤트 로그를 관리하는 애플리케이션 서비스 모듈.

카메라별 객체 탐지 결과를 전달받아 관심 객체를 필터링하고,
탐지 개수 및 임계값 초과 여부를 안정화한다.

확정된 이벤트는 로그 저장소에 전달하여 CSV에 저장한다.

이 서비스는 YOLO 객체 탐지와 CSV 파일 저장을 직접 수행하지 않고,
기존 도메인 정책 및 외부에서 주입받은 저장소를 사용한다.
"""

import logging

from collections import Counter
from collections.abc import Callable
from dataclasses import replace
from datetime import datetime
from threading import Lock
from time import monotonic
from typing import Protocol

from miniproject.domain.models.camera import Camera
from miniproject.domain.models.detection import Detection

from miniproject.domain.policies.event_logging_policy import (
    StableState,
    evaluate_events
)


class EventLogRepository(Protocol):
    """
    이벤트 로그 저장소가 제공해야 하는 동작을 정의하는 인터페이스.

    EventLoggingService가 구체적인 CSV 구현에 직접 의존하지
    않도록 저장 메서드의 형식만 정의한다.
    """

    def append(
        self,
        timestamp: datetime,
        camera_id: str,
        camera_name: str,
        class_name: str,
        events: list[tuple[str, int | None, int]]
    ) -> None:
        """
        확정된 이벤트 목록을 저장한다.
        """
        ...


class EventLoggingService:
    """
    카메라별 객체 탐지 이벤트를 관리하는 서비스 클래스.

    관심 객체 필터링, 객체 개수 집계, 카메라별 상태 관리,
    이벤트 발생 조건 판정 및 저장소 연동을 담당한다.

    Attributes:
        _repository:
            이벤트 로그 저장소.

        _target_classes:
            관심 객체 종류와 허용 최대 개수.

        _stable_seconds:
            상태 안정화에 필요한 시간.

        _clock:
            상태 안정화 시간 측정 함수.

        _wall_clock:
            이벤트 발생 일시를 반환하는 함수.

        _states:
            카메라 ID별, 객체 종류별 안정화 상태.

        _lock:
            여러 카메라 스레드의 상태 등록 및 초기화 보호용 Lock.
    """

    def __init__(
        self,
        repository: EventLogRepository,
        target_classes: dict[str, int],
        stable_seconds: float = 1.0,
        clock: Callable[[], float] = monotonic,
        wall_clock: Callable[[], datetime] = datetime.now
    ) -> None:
        """
        이벤트 로그 서비스를 초기화한다.

        Args:
            repository:
                이벤트 로그를 저장할 저장소 객체.

            target_classes:
                관심 객체 종류와 허용 개수를 정의한 딕셔너리.

                예시:
                    {"person": 5, "car": 3}

            stable_seconds:
                상태를 확정하는 데 필요한 유지 시간(초).

            clock:
                경과 시간을 측정하기 위한 함수.
                기본값은 time.monotonic이다.

            wall_clock:
                실제 이벤트 발생 시간을 반환하는 함수.
                기본값은 datetime.now이다.
        """

        # 외부에서 생성한 저장소 객체를 주입받는다.
        self._repository = repository

        # 외부 설정값의 변경이 서비스 내부에 영향을 주지 않도록
        # 딕셔너리를 복사하여 저장한다.
        self._target_classes = target_classes.copy()

        # 상태 안정화 설정 시간
        self._stable_seconds = stable_seconds

        # 경과 시간과 실제 기록 시간 측정 함수를 구분한다.
        self._clock = clock
        self._wall_clock = wall_clock

        # 카메라별, 객체 종류별 상태 관리 공간
        #
        # 구조:
        # {
        #     camera_id: {
        #         class_name: (
        #             count_state,
        #             threshold_state
        #         )
        #     }
        # }
        self._states: dict[
            str,
            dict[str, tuple[StableState, StableState]]
        ] = {}

        # 공유 상태 딕셔너리의 등록 및 삭제를 보호한다.
        self._lock = Lock()

    def _get_camera_states(
        self,
        camera_id: str
    ) -> dict[str, tuple[StableState, StableState]]:
        """
        특정 카메라의 객체별 상태 정보를 반환한다.

        카메라가 최초로 관측된 경우 관심 객체마다
        개수 안정화 상태와 임계값 안정화 상태를 생성한다.

        Args:
            camera_id:
                카메라의 고유 식별자.

        Returns:
            객체 종류별 안정화 상태 딕셔너리.
        """

        # 여러 카메라가 동시에 상태를 초기화할 수 있으므로
        # 공유 딕셔너리에 접근하는 구간을 보호한다.
        with self._lock:

            # 해당 카메라의 상태가 아직 등록되지 않았다면
            # 관심 객체별 상태를 초기화한다.
            if camera_id not in self._states:

                self._states[camera_id] = {
                    class_name: (
                        StableState(stable_value=0),
                        StableState(stable_value=False)
                    )
                    for class_name in self._target_classes
                }

            return self._states[camera_id]

    def observe(
        self,
        camera: Camera,
        detections: tuple[Detection, ...]
    ) -> None:
        """
        카메라의 탐지 결과를 전달받아 이벤트를 처리한다.

        관심 객체만 집계하고 개수 변화 및 임계값 초과 여부를
        안정화한 후 확정된 이벤트를 저장소에 전달한다.

        Args:
            camera:
                탐지 결과를 전달한 카메라 정보.

            detections:
                하나의 정상 프레임에서 탐지된 객체 목록.

        Note:
            detections가 빈 튜플인 경우는 정상적인 탐지 결과에서
            객체가 발견되지 않았다는 의미로 처리한다.

            카메라 연결 실패 또는 추론 실패를 빈 튜플로
            전달해서는 안 된다.

            현재 프로젝트의 카메라별 단일 worker 구조를
            전제로 동일 카메라의 관측 결과는 순차 처리한다.
        """

        # ====================================================
        # 1. 현재 시간 확인
        # ====================================================

        # 프레임 내 모든 관심 객체에 동일한 관측 시간을 적용한다.
        now = self._clock()

        # 이벤트가 발생한 경우 사용할 실제 기록 일시이다.
        timestamp = self._wall_clock()

        # ====================================================
        # 2. 관심 객체별 개수 집계
        # ====================================================

        # Counter를 이용하여 동일한 label을 가진 객체의
        # 개수를 자동으로 집계한다.
        #
        # 설정에 존재하지 않는 객체는 집계에서 제외한다.
        counts = Counter(
            detection.label
            for detection in detections
            if detection.label in self._target_classes
        )

        # ====================================================
        # 3. 카메라별 상태 조회
        # ====================================================

        # 카메라 이름이 아닌 고유 ID를 기준으로 관리한다.
        camera_states = self._get_camera_states(
            camera.camera_id
        )

        # ====================================================
        # 4. 관심 객체별 이벤트 판정
        # ====================================================

        for class_name, threshold in self._target_classes.items():

            # 해당 관심 객체의 현재 탐지 개수를 조회한다.
            #
            # 탐지 결과에 객체가 존재하지 않는 경우에는
            # 개수가 0인 것으로 처리한다.
            observed_count = counts.get(class_name, 0)

            # 개수 및 임계값 안정화 상태를 가져온다.
            count_state, threshold_state = camera_states[class_name]

            # 상태 객체를 복사하여 이벤트 판정을 수행한다.
            #
            # CSV 저장이 실패하더라도 기존 확정 상태가 먼저
            # 변경되어 이벤트가 유실되는 것을 방지하기 위함이다.
            next_count_state = replace(count_state)
            next_threshold_state = replace(threshold_state)

            # 기존 도메인 정책을 호출하여 이벤트를 판정한다.
            events = evaluate_events(
                count_state=next_count_state,
                threshold_state=next_threshold_state,
                observed_count=observed_count,
                threshold=threshold,
                now=now,
                stable_seconds=self._stable_seconds
            )

            # ====================================================
            # 5. 발생한 이벤트 저장
            # ====================================================

            if events:

                try:
                    # 확정된 이벤트를 저장소에 전달한다.
                    self._repository.append(
                        timestamp=timestamp,
                        camera_id=camera.camera_id,
                        camera_name=camera.name,
                        class_name=class_name,
                        events=events
                    )

                except OSError:

                    # CSV 저장 실패로 인해 영상 처리 기능 전체가
                    # 종료되지 않도록 오류를 처리한다.
                    logging.getLogger(__name__).exception(
                        "Event log write failed: camera=%s, class=%s",
                        camera.camera_id,
                        class_name
                    )

                    # 기존 상태를 유지하여 이후 관측에서
                    # 이벤트를 다시 판정할 수 있도록 한다.
                    continue

            # ====================================================
            # 6. 상태 갱신
            # ====================================================

            # 저장에 성공했거나 발생한 이벤트가 없는 경우
            # 변경된 후보 및 확정 상태를 반영한다.
            camera_states[class_name] = (
                next_count_state,
                next_threshold_state
            )

    def reset(self, camera_id: str) -> None:
        """
        특정 카메라의 안정화 상태를 초기화한다.

        카메라 연결 종료 또는 worker 교체 이후,
        이전 연결의 후보 상태를 사용하지 않기 위해 호출한다.

        Args:
            camera_id:
                상태를 초기화할 카메라 고유 식별자.

        Note:
            worker가 해당 카메라의 관측 처리를 종료한 뒤
            호출하는 것을 전제로 한다.

            기존 상태가 없더라도 오류를 발생시키지 않는다.
        """

        with self._lock:

            # 해당 카메라의 상태를 삭제한다.
            # 키가 존재하지 않으면 None을 반환한다.
            self._states.pop(camera_id, None)
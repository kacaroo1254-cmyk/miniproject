"""
이벤트 로그 상태 안정화 정책 모듈.

객체 탐지 과정에서 발생하는 일시적인 오탐지와 미탐지로 인해
불필요한 이벤트 로그가 기록되는 것을 방지한다.

새로운 관측값이 설정된 시간 동안 동일하게 유지되면
해당 값을 새로운 확정 상태로 변경한다.

주요 적용 대상:
    1. 탐지 객체 개수 변화
    2. 임계값 초과 및 정상 복귀

이 모듈은 상태 변화 여부만 판단하며,
CSV 파일 저장이나 객체 탐지는 직접 수행하지 않는다.
"""

from dataclasses import dataclass


@dataclass
class StableState:
    """
    상태 안정화에 필요한 정보를 관리하는 데이터 클래스.

    현재 확정된 상태와 변경 여부를 확인 중인 후보 상태,
    후보 상태가 최초로 관측된 시간을 관리한다.

    Attributes:
        stable_value (int | bool):
            현재 확정된 상태값.
            객체 개수 또는 임계값 초과 여부를 저장한다.

        candidate_value (int | bool | None):
            새로운 확정 상태가 되기 위해 확인 중인 후보값.
            확인 중인 후보가 없으면 None이다.

        candidate_since (float | None):
            후보 상태가 최초로 관측된 시간.
            확인 중인 후보가 없으면 None이다.

    Examples:
        객체 개수 안정화 상태 생성:
            count_state = StableState(stable_value=0)

        임계값 안정화 상태 생성:
            threshold_state = StableState(stable_value=False)
    """

    # 현재 확정된 상태값
    stable_value: int | bool

    # 안정화 여부를 확인 중인 후보 상태값
    candidate_value: int | bool | None = None

    # 후보 상태가 처음 관측된 시간
    candidate_since: float | None = None


def update_stable_state(
    state: StableState,
    observed_value: int | bool,
    now: float,
    stable_seconds: float = 1.0
) -> bool:
    """
    새로운 관측값을 기준으로 상태 안정화를 수행한다.

    관측값이 기존 확정값과 다르면 후보 상태로 등록하고,
    동일한 후보 상태가 설정된 시간 이상 유지되었을 때
    새로운 확정 상태로 변경한다.

    상태 변화가 확정되면 True를 반환하며,
    변화가 없거나 안정화 진행 중이면 False를 반환한다.

    Args:
        state (StableState):
            현재 확정 상태와 후보 상태를 관리하는 객체.
            함수 내부에서 해당 객체의 상태값을 변경한다.

        observed_value (int | bool):
            현재 관측된 값.
            객체 개수 또는 임계값 초과 여부를 전달한다.
            하나의 상태 객체에는 동일한 자료형을 사용한다.

        now (float):
            현재 관측 시간.
            실제 실행에서는 time.monotonic()의 반환값을 사용하며,
            테스트에서는 가상의 시간값을 전달할 수 있다.

        stable_seconds (float):
            상태를 확정하기 위해 동일한 후보값이
            유지되어야 하는 시간(초).
            기본값은 1.0초이며 양수 사용을 전제로 한다.

    Returns:
        bool:
            True:
                후보 상태가 안정화되어 새로운 상태로 확정됨.

            False:
                기존 상태 유지 또는 후보 상태 안정화 진행 중.

    Note:
        이 함수는 실제 시간을 직접 측정하지 않는다.
        외부에서 현재 시간을 전달받아 처리하므로
        테스트 시 실제 대기 시간 없이 검증할 수 있다.

        또한 이벤트 종류를 결정하거나 CSV를 저장하지 않는다.
        해당 기능은 EventLoggingService에서 담당한다.
    """

    # ====================================================
    # 1. 현재 관측값과 기존 확정값이 동일한 경우
    # ====================================================

    # 예시:
    # 확정값 2 → 후보값 3 → 현재 관측값 2
    #
    # 관측값이 기존 확정값으로 돌아왔으므로
    # 이전에 확인 중이던 후보 상태를 취소한다.
    # 새로운 상태 변화가 발생하지 않았으므로 False를 반환한다.
    if observed_value == state.stable_value:
        state.candidate_value = None
        state.candidate_since = None

        return False

    # ====================================================
    # 2. 새로운 후보 상태가 관측된 경우
    # ====================================================

    # 예시:
    # 확정값 2 → 후보값 3 → 현재 관측값 4
    #
    # 기존 후보값과 다른 값이 새롭게 관측되었으므로
    # 기존 후보 상태를 관측값으로 변경하고,
    # 안정화 시작 시간을 현재 시간으로 초기화한다.
    #
    # 새로운 후보는 아직 충분한 시간 동안 유지되지 않았으므로
    # 확정 상태를 변경하지 않고 False를 반환한다.
    if observed_value != state.candidate_value:
        state.candidate_value = observed_value
        state.candidate_since = now

        return False

    # ====================================================
    # 3. 후보 상태의 안정화 시간 확인
    # ====================================================

    # 후보 상태의 시작 시간이 존재하지 않는 경우
    # 경과 시간을 계산할 수 없으므로 상태를 변경하지 않는다.
    #
    # None과 실수값을 연산할 때 발생할 수 있는
    # TypeError를 방지하기 위한 방어 코드이다.
    if state.candidate_since is None:
        return False

    # 현재 시간에서 후보 상태가 최초로 관측된 시간을 빼면
    # 후보 상태가 유지된 경과 시간을 계산할 수 있다.
    #
    # 예시:
    # 현재 시간: 0.5초
    # 후보 시작 시간: 0.0초
    # 안정화 기준: 1.0초
    #
    # 0.5 - 0.0 = 0.5초
    # 아직 1초가 지나지 않았으므로 상태를 확정하지 않는다.
    if now - state.candidate_since < stable_seconds:
        return False

    # ====================================================
    # 4. 안정화가 완료된 후보 상태 확정
    # ====================================================

    # 동일한 후보값이 설정된 안정화 시간 이상 유지되었다.
    # 따라서 현재 관측값을 새로운 확정 상태값으로 변경한다.
    #
    # 예시:
    # 기존 확정값: 2
    # 후보값: 3
    # 후보 유지 시간: 1.0초
    # 새로운 확정값: 3
    state.stable_value = observed_value

    # 후보 상태가 확정되었으므로
    # 기존 후보 상태와 시작 시간을 초기화한다.
    state.candidate_value = None
    state.candidate_since = None

    # 상태가 변경되었음을 호출한 서비스에 알린다.
    # 서비스에서는 반환값이 True인 경우
    # 이벤트 종류를 판단하고 로그 기록을 진행할 수 있다.
    return True


def evaluate_events(
    count_state: StableState,
    threshold_state: StableState,
    observed_count: int,
    threshold: int,
    now: float,
    stable_seconds: float = 1.0
) -> list[tuple[str, int | None, int]]:
    """
    객체 탐지 개수를 기준으로 발생한 이벤트를 판정한다.

    객체 개수 변화와 임계값 초과 여부를 독립적으로 안정화하여
    일시적인 오탐지로 인해 불필요한 이벤트가 발생하는 것을 방지한다.

    하나의 관측 결과에서 여러 이벤트가 발생할 수 있으므로
    확정된 이벤트들을 리스트에 저장하여 반환한다.

    Args:
        count_state (StableState):
            객체 개수의 확정 상태와 후보 상태를 관리하는 객체.

        threshold_state (StableState):
            임계값 초과 여부의 확정 상태와 후보 상태를
            관리하는 객체.

        observed_count (int):
            현재 프레임에서 관측된 객체의 개수.

        threshold (int):
            허용 가능한 최대 객체 개수.
            관측 개수가 해당 값을 초과할 경우
            임계값 초과 상태로 판단한다.

        now (float):
            현재 관측 시간.
            상태 안정화에 필요한 경과 시간 계산에 사용한다.

        stable_seconds (float):
            상태를 확정하기 위해 유지되어야 하는 시간(초).
            기본값은 1.0초이다.

    Returns:
        list[tuple[str, int | None, int]]:
            확정된 이벤트 목록.

            각 튜플은 다음 순서로 구성된다.
                1. 이벤트 종류
                2. 이전 객체 개수
                3. 현재 객체 개수

            확정된 이벤트가 없으면 빈 리스트를 반환한다.

            임계값 관련 이벤트에서는 이전 개수가 확정되지
            않았을 수 있으므로 None을 사용한다.

    Note:
        이 함수는 이벤트 발생 여부만 판정하며
        CSV 파일 저장은 직접 수행하지 않는다.
    """

    # 이번 관측 과정에서 발생한 이벤트를 저장할 리스트
    events: list[tuple[str, int | None, int]] = []

    # ====================================================
    # 1. 객체 개수 변화 판정
    # ====================================================

    # 상태 안정화 함수에서 확정값을 변경하기 전에
    # 기존 확정 개수를 별도로 보관한다.
    previous_count = int(count_state.stable_value)

    # 현재 관측 개수가 안정화되었는지 확인한다.
    #
    # 동일한 개수가 안정화 시간 이상 유지되었다면
    # count_state.stable_value가 새로운 개수로 변경되고
    # True를 반환한다.
    count_changed = update_stable_state(
        state=count_state,
        observed_value=observed_count,
        now=now,
        stable_seconds=stable_seconds
    )

    # 객체 개수 변화가 확정되었을 때만
    # COUNT_CHANGED 이벤트를 추가한다.
    if count_changed:
        events.append((
            "COUNT_CHANGED",
            previous_count,
            int(count_state.stable_value)
        ))

    # ====================================================
    # 2. 현재 임계값 초과 여부 계산
    # ====================================================

    # 예시: 허용 개수가 5개인 경우
    #
    # 관측 개수 4 → False (정상)
    # 관측 개수 5 → False (정상)
    # 관측 개수 6 → True  (초과)
    #
    # 개수 안정화 여부와 관계없이 현재 관측값을 기준으로
    # 임계값 초과 여부를 계산한다.
    is_exceeded = observed_count > threshold

    # ====================================================
    # 3. 임계값 초과 상태 안정화
    # ====================================================

    # 개수 안정화 상태와 임계값 안정화 상태를
    # 서로 독립적으로 관리한다.
    #
    # 예를 들어 관측 개수가 6 → 7 → 8로 변경되더라도
    # 허용 개수가 5라면 임계값 초과 상태는 계속 True이다.
    #
    # 따라서 개수가 안정화되지 않더라도
    # 임계값 초과 이벤트는 정상적으로 확정할 수 있다.
    threshold_changed = update_stable_state(
        state=threshold_state,
        observed_value=is_exceeded,
        now=now,
        stable_seconds=stable_seconds
    )

    # ====================================================
    # 4. 임계값 초과 또는 정상 복귀 이벤트 생성
    # ====================================================

    # 임계값 상태의 변화가 확정되었을 때만
    # 관련 이벤트를 추가한다.
    if threshold_changed:

        # 확정된 임계값 상태가 True라면
        # 정상 상태에서 초과 상태로 변경된 경우이다.
        if threshold_state.stable_value:
            events.append((
                "THRESHOLD_EXCEEDED",
                None,
                observed_count
            ))

        # 확정된 임계값 상태가 False라면
        # 초과 상태에서 정상 상태로 복귀한 경우이다.
        else:
            events.append((
                "THRESHOLD_RECOVERED",
                None,
                observed_count
            ))

    # ====================================================
    # 5. 확정된 이벤트 목록 반환
    # ====================================================

    # 발생한 이벤트가 없다면 빈 리스트를 반환한다.
    # 반환된 이벤트 목록은 추후 EventLoggingService에서
    # CSV 저장소로 전달할 예정이다.
    return events

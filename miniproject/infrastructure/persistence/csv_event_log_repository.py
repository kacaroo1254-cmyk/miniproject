"""
조건별 이벤트 로그를 CSV 파일로 저장하는 모듈.

이벤트 로그를 날짜별로 구분하여 저장하며,
파일이 최초로 생성되는 경우 CSV 헤더를 작성한다.

여러 카메라 스레드에서 동시에 로그 저장을 요청할 수 있으므로
threading.Lock을 사용하여 동일 저장소의 동시 쓰기를 방지한다.

이 모듈은 파일 저장만 담당하며,
객체 탐지 및 이벤트 발생 조건은 직접 판단하지 않는다.
"""

import csv

from datetime import datetime
from pathlib import Path
from threading import Lock


class CsvEventLogRepository:
    """
    조건별 이벤트 로그를 CSV 파일에 저장하는 클래스.

    날짜별 CSV 파일 생성, 헤더 작성, 데이터 추가 저장,
    스레드 간 동시 접근 제어를 담당한다.

    Attributes:
        HEADERS (tuple[str, ...]):
            CSV 파일에 사용되는 컬럼 이름.

        _directory (Path):
            이벤트 로그 파일을 저장할 디렉터리 경로.

        _lock (Lock):
            동일 저장소 인스턴스의 동시 쓰기를 방지하기 위한 객체.
    """

    # ====================================================
    # CSV 컬럼 정의
    # ====================================================

    # 모든 CSV 파일에서 동일한 컬럼 구조를 사용한다.
    HEADERS = (
        "timestamp",
        "camera_id",
        "camera_name",
        "class_name",
        "event_type",
        "previous_count",
        "current_count"
    )

    def __init__(self, directory: Path) -> None:
        """
        CSV 이벤트 로그 저장소를 초기화한다.

        Args:
            directory (Path):
                날짜별 CSV 파일을 저장할 디렉터리 경로.

        Note:
            생성자에서는 디렉터리나 CSV 파일을 직접 생성하지 않는다.
            실제 이벤트가 발생하여 append()가 호출될 때 생성한다.
        """

        # 로그 파일 저장 디렉터리
        self._directory = Path(directory)

        # 여러 카메라 스레드의 동시 쓰기를 방지하기 위한 Lock
        self._lock = Lock()

    def append(
        self,
        timestamp: datetime,
        camera_id: str,
        camera_name: str,
        class_name: str,
        events: list[tuple[str, int | None, int]]
    ) -> None:
        """
        발생한 이벤트들을 날짜별 CSV 파일에 추가 저장한다.

        동일한 날짜의 CSV 파일이 이미 존재하면 데이터를 추가하고,
        파일이 존재하지 않으면 새로운 파일을 생성한다.

        Args:
            timestamp (datetime):
                이벤트 발생 일시.
                전달받은 날짜와 시간을 기준으로 저장한다.

            camera_id (str):
                카메라의 고유 식별자.

            camera_name (str):
                이벤트 발생 당시 카메라의 표시 이름.

            class_name (str):
                이벤트가 발생한 탐지 객체의 종류.

            events (list[tuple[str, int | None, int]]):
                저장할 이벤트 목록.

                각 이벤트는 다음 구조를 가진다.
                    (이벤트 종류, 이전 개수, 현재 개수)

        Returns:
            None

        Raises:
            OSError:
                디렉터리 생성 또는 CSV 파일 저장에 실패한 경우.

        Note:
            이전 개수가 None이면 CSV에는 빈 값으로 저장된다.
            파일 저장 오류는 호출한 서비스에서 처리할 수 있도록
            이 메서드에서 임의로 무시하지 않는다.
        """

        # ====================================================
        # 1. 저장할 이벤트가 있는지 확인
        # ====================================================

        # 발생한 이벤트가 없다면 파일을 생성하거나
        # 열 필요가 없으므로 바로 함수를 종료한다.
        if not events:
            return

        # ====================================================
        # 2. 날짜별 파일명 생성
        # ====================================================

        # 이벤트 발생 날짜를 파일명으로 사용한다.
        # 예시: 2026-12-24.csv
        file_name = timestamp.strftime("%Y-%m-%d") + ".csv"

        # 저장 디렉터리와 파일명을 결합하여
        # 최종 CSV 파일 경로를 구성한다.
        file_path = self._directory / file_name

        # CSV에 기록할 실제 발생 일시를 문자열로 변환한다.
        # 예시: 2026-12-24 10:30:00
        timestamp_text = timestamp.strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        # ====================================================
        # 3. 여러 스레드의 동시 쓰기 방지
        # ====================================================

        # 하나의 저장소 인스턴스를 공유하는 여러 스레드가
        # 동시에 CSV 파일을 열고 기록하지 못하도록 제한한다.
        #
        # with 블록이 종료되면 Lock은 자동으로 해제된다.
        with self._lock:

            # 저장 디렉터리가 존재하지 않으면 생성한다.
            #
            # parents=True:
            #     상위 디렉터리도 함께 생성한다.
            #
            # exist_ok=True:
            #     이미 디렉터리가 존재해도 오류를 발생시키지 않는다.
            self._directory.mkdir(
                parents=True,
                exist_ok=True
            )

            # ====================================================
            # 4. CSV 파일 열기
            # ====================================================

            # "a":
            #     기존 파일을 유지하면서 마지막에 데이터를 추가한다.
            #
            # newline="":
            #     Windows에서 CSV 기록 시 불필요한 빈 줄이
            #     추가되는 것을 방지한다.
            #
            # encoding="utf-8-sig":
            #     UTF-8 BOM 형식으로 저장하여 Excel에서
            #     한글을 정상적으로 인식할 수 있도록 돕는다.
            with file_path.open(
                mode="a",
                newline="",
                encoding="utf-8-sig"
            ) as file:

                # CSV 데이터를 기록하기 위한 writer 객체 생성
                writer = csv.writer(file)

                # ====================================================
                # 5. CSV 헤더 작성
                # ====================================================

                # 파일의 현재 위치가 0이면 비어 있는 파일이다.
                # 빈 파일에만 헤더를 작성하여 중복 기록을 방지한다.
                if file.tell() == 0:
                    writer.writerow(self.HEADERS)

                # ====================================================
                # 6. 이벤트 데이터 추가 저장
                # ====================================================

                # 하나의 관측 결과에서 발생한 여러 이벤트를
                # 각각 CSV 한 행으로 추가한다.
                for event_type, previous_count, current_count in events:

                    writer.writerow((
                        timestamp_text,
                        camera_id,
                        camera_name,
                        class_name,
                        event_type,
                        previous_count,
                        current_count
                    ))
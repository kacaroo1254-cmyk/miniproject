"""
탐지 사진 정보 저장소 모듈.

담당 기능:
    1. 탐지 사진의 정보를 CSV 파일에 저장한다.
    2. CSV 파일이 없는 경우 자동으로 생성한다.
    3. 최초 생성 시 CSV 헤더를 작성한다.
    4. 여러 카메라의 동시 CSV 접근을 제어한다.

기존 탐지 로그 및 이벤트 로그와 별도로 관리한다.
"""

import csv

from pathlib import Path
from datetime import datetime
from threading import Lock
from collections.abc import Mapping


# 동일 프로세스에서 CSV 읽기 및 쓰기 작업을 보호한다.
_CSV_LOCK = Lock()


class PhotoRepository:
    """탐지 사진의 메타데이터를 저장하는 클래스."""

    def __init__(self, csv_path: Path) -> None:
        """
        사진 정보 저장소를 초기화한다.

        Args:
            csv_path: 사진 정보를 저장할 CSV 파일 경로
        """

        self._csv_path = csv_path

    def append_photo(
        self,
        timestamp: datetime,
        camera_id: str,
        camera_name: str,
        counts: Mapping[str, int],
        filename: str
    ) -> None:
        """
        저장된 사진의 탐지 정보를 CSV 파일에 추가한다.

        Args:
            timestamp: 사진 저장 시각
            camera_id: 카메라 고유 식별자
            camera_name: 사진 저장 당시 카메라 이름
            counts: 객체 종류별 탐지 개수
            filename: 저장된 사진 파일명
        """

        # 날짜와 시간을 문자열로 변환한다.
        timestamp_text = timestamp.strftime(
            "%Y-%m-%d %H:%M:%S"
        )

        # CSV 파일의 동시 쓰기 작업을 보호한다.
        with _CSV_LOCK:

            # CSV 저장 폴더가 없다면 생성한다.
            self._csv_path.parent.mkdir(
                parents=True,
                exist_ok=True
            )

            # CSV 파일을 추가 모드로 열어 기존 정보를 유지한다.
            # utf-8-sig: 한글 데이터의 Excel 호환성을 고려한다.
            with self._csv_path.open(
                "a",
                newline="",
                encoding="utf-8-sig"
            ) as file:

                writer = csv.writer(file)

                # 파일이 비어 있는 경우 최초 헤더를 작성한다.
                if file.tell() == 0:
                    writer.writerow([
                        "시각",
                        "카메라ID",
                        "카메라",
                        "종류",
                        "개수",
                        "사진"
                    ])

                # 동일 사진에서 탐지된 객체 종류별로
                # 각각의 CSV 행을 작성한다.
                for label, count in counts.items():
                    writer.writerow([
                        timestamp_text,
                        camera_id,
                        camera_name,
                        label,
                        count,
                        filename
                    ])

    def read_rows(self) -> list[dict]:
        """
        CSV에 저장된 전체 탐지 사진 정보를 조회한다.

        Returns:
            list[dict]:
                각 CSV 행을 딕셔너리로 변환한 목록.
                파일이 존재하지 않으면 빈 리스트를 반환한다.
        """

        # 사진 기록 중에 동시에 파일을 읽는 상황을 보호한다.
        with _CSV_LOCK:

            # 아직 저장된 사진 정보가 없는 경우
            if not self._csv_path.exists():
                return []

            # CSV 파일을 읽기 모드로 연다.
            with self._csv_path.open(
                "r",
                newline="",
                encoding="utf-8-sig"
            ) as file:

                # CSV 헤더를 Key로 사용하여
                # 각각의 행을 딕셔너리 형태로 변환한다.
                return list(csv.DictReader(file))
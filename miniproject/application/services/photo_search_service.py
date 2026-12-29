"""
탐지 사진 검색 서비스 모듈.

담당 기능:
    1. 저장된 탐지 사진 정보를 조회한다.
    2. 카메라 고유 식별자(camera_id) 및 객체 종류로 검색한다.
    3. 날짜 및 시간 범위로 검색한다.
    4. 존재하지 않는 사진을 검색 결과에서 제외한다.
    5. 동일 사진의 중복 출력을 방지한다.
    6. 최근 저장된 사진부터 반환한다.
"""

from pathlib import Path
from datetime import datetime

from miniproject.infrastructure.persistence.photo_repository import (
    PhotoRepository
)


class PhotoSearchService:
    """탐지 사진의 검색 조건을 처리하는 서비스."""

    def __init__(
        self,
        repository: PhotoRepository,
        snapshot_directory: Path
    ) -> None:
        """
        사진 검색 서비스를 초기화한다.

        Args:
            repository: 사진 정보 저장소
            snapshot_directory: 실제 사진 저장 폴더
        """

        self._repository = repository
        self._snapshot_directory = snapshot_directory

    def search(
        self,
        camera_id: str = "",
        label: str = "",
        date: str = "",
        time_from: str = "",
        time_to: str = ""
    ) -> list[dict]:
        """
        입력된 조건에 해당하는 탐지 사진을 검색한다.

        Args:
            camera_id: 카메라 고유 식별자
            label: 탐지 객체 종류
            date: 검색 날짜(YYYY-MM-DD)
            time_from: 시작 시간(HH:MM)
            time_to: 종료 시간(HH:MM)

        Returns:
            검색 조건에 해당하는 사진 정보 목록
        """

        # 1. 검색 조건으로 전달된 날짜와 시간 검증
        search_date = (
            datetime.strptime(date, "%Y-%m-%d").date()
            if date else None
        )

        start = (
            datetime.strptime(time_from, "%H:%M").time()
            if time_from else None
        )

        end = (
            datetime.strptime(time_to, "%H:%M").time()
            if time_to else None
        )

        # 시작 시간이 종료 시간보다 늦은 경우 오류 처리
        if start and end and start > end:
            raise ValueError(
                "시작 시간은 종료 시간보다 늦을 수 없습니다."
            )

        # 2. CSV에 저장된 전체 사진 정보 조회
        rows = self._repository.read_rows()

        # 사진 파일명을 Key로 사용하여 중복 사진을 관리한다.
        found = {}

        # 3. CSV의 각 행을 검색 조건과 비교한다.
        for row in rows:

            try:
                captured_at = datetime.strptime(
                    row["시각"], "%Y-%m-%d %H:%M:%S"
                )

                filename = row["사진"]
                object_label = row["종류"]
                count = int(row["개수"])

                # 사진 저장 당시의 카메라 이름
                camera_name = row["카메라"]
                # CSV에 저장된 카메라 고유 식별자
                saved_camera_id = row["카메라ID"]

            except (KeyError, TypeError, ValueError):
                # 기록이 누락되거나 잘못된 데이터는 제외한다.
                continue

            # 잘못된 파일명과 경로 이동을 방지한다.
            if (
                not filename
                or "/" in filename
                or "\\" in filename
                or not filename.lower().endswith(".jpg")
                or not object_label
                or count <= 0
            ):
                continue

            # 4. 카메라 고유 식별자 검색
            # 검색 조건으로 전달된 ID와 CSV에 저장된 ID를 비교한다.
            if camera_id and saved_camera_id != camera_id:
                continue

            # 5. 날짜 검색
            if search_date and captured_at.date() != search_date:
                continue

            # 6. 시간 범위 검색
            # 분 단위 검색을 위해 초 단위를 제거한다.
            clock = captured_at.time().replace(second=0)

            if start and clock < start:
                continue

            if end and clock > end:
                continue

            # 7. 실제 사진 파일이 존재하는지 확인한다.
            photo_path = self._snapshot_directory / filename

            if not photo_path.is_file():
                continue

            # 8. 동일한 사진이 여러 번 출력되지 않도록 관리한다.
            if filename not in found:

                found[filename] = {
                    "사진": filename,
                    "시각": row["시각"],
                    "camera_id": saved_camera_id,
                    "name": camera_name,
                    "탐지정보": {}
                }

            # 동일 사진에 포함된 객체 종류 및 개수를 저장한다.
            found[filename]["탐지정보"][object_label] = count

        # 9. 객체 종류 검색
        # 검색한 객체가 포함된 사진만 선택한다.
        results = [
            photo
            for photo in found.values()
            if not label or label in photo["탐지정보"]
        ]

        # 10. 최신 저장 시각을 기준으로 내림차순 정렬한다.
        results.sort(
            key=lambda photo: photo["시각"],
            reverse=True
        )

        # 검색 결과가 지나치게 많아지는 것을 방지한다.
        # 최신 사진 최대 60장을 반환한다.
        return results[:60]

    def get_options(self) -> dict:
        """
        탐지 사진 검색에 사용할 옵션 목록을 반환한다.

        Returns:
            cameras: 카메라 고유 식별자 및 이름 목록
            labels: 저장 기록에 존재하는 객체 종류 목록

        동일한 카메라 ID 및 객체 종류는 중복 제거하며,
        실제 사진이 존재하는 기록만 대상으로 한다.
        동일한 카메라 ID는 가장 최근 사진 기록의 이름을 사용한다.
        """

        # CSV에 저장된 전체 사진 정보 조회
        rows = self._repository.read_rows()

        # 카메라 ID를 Key로 사용하여 중복 카메라를 관리한다.
        cameras = {}
        # 객체 종류의 중복을 제거한다.
        labels = set()

        for row in rows:

            # CSV에서 실제 사진 파일명 조회
            filename = row.get("사진")

            # 잘못된 파일명 또는 JPEG가 아닌 파일 제외
            if (
                not filename
                or "/" in filename
                or "\\" in filename
                or not filename.lower().endswith(".jpg")
            ):
                continue

            # 실제 사진이 존재하지 않는 기록은 제외한다.
            photo_path = self._snapshot_directory / filename

            if not photo_path.is_file():
                continue

            # 카메라 고유 식별자와 저장 당시 이름 추출
            camera_id = row.get("카메라ID")
            camera_name = row.get("카메라")
            captured_at = row.get("시각", "")
            label = row.get("종류")

            # 유효한 카메라 정보만 저장한다.
            if camera_id and camera_name and captured_at:

                # 동일한 카메라 ID의 기록이 없거나
                # 기존 기록보다 최근에 저장된 사진인 경우 갱신한다.
                if (
                        camera_id not in cameras
                        or captured_at > cameras[camera_id]["captured_at"]
                ):
                    cameras[camera_id] = {
                        "camera_id": camera_id,
                        "name": camera_name,
                        "captured_at": captured_at
                    }

            # 탐지 객체 종류의 중복을 제거한다.
            if label:
                labels.add(label)

        # 카메라 ID와 이름만 API 응답에 포함한다.
        camera_options = [
            {
                "camera_id": camera["camera_id"],
                "name": camera["name"]
            }
            for camera in cameras.values()
        ]

        # 카메라 이름을 기준으로 정렬한다.
        camera_options.sort(
            key=lambda camera: (
                camera["name"],
                camera["camera_id"]
            )
        )

        return {
            "cameras": camera_options,
            "labels": sorted(labels)
        }

import csv

from datetime import datetime

from pathlib import Path
from threading import Lock


class CsvRecordingRepository:
    """녹화 이력을 CSV 파일에 저장하고 조회하는 저장소."""

    HEADERS = (
        "recording_id",
        "camera_id",
        "camera_name",
        "started_at",
        "name",
        "status",
    )

    def __init__(self, directory: Path) -> None:
        self._directory = Path(directory)
        self._file_path = self._directory / "recordings.csv"
        self._lock = Lock()


    def add(
        self,
        recording_id: str,
        camera_id: str,
        camera_name: str,
        started_at: datetime,
        name: str,
    ) -> None:
        """새로운 녹화 시작 정보를 CSV에 저장한다."""

        self._directory.mkdir(parents=True, exist_ok=True)

        with self._lock:
            with self._file_path.open(
                mode="a",
                newline="",
                encoding="utf-8-sig",
            ) as file:
                writer = csv.writer(file)

                # 파일이 비어 있을 때만 헤더 작성
                if file.tell() == 0:
                    writer.writerow(self.HEADERS)

                writer.writerow((
                    recording_id,
                    camera_id,
                    camera_name,
                    started_at.isoformat(timespec="seconds"),
                    name,
                    "recording",
                ))

    def complete(self, recording_id: str) -> None:
        """녹화가 끝난 항목의 상태를 completed로 변경한다."""

        with self._lock:
            if not self._file_path.is_file():
                return

            with self._file_path.open(
                mode="r",
                newline="",
                encoding="utf-8-sig",
            ) as file:
                rows = list(csv.DictReader(file))

            updated = False

            for row in rows:
                if row["recording_id"] == recording_id:
                    row["status"] = "completed"
                    updated = True
                    break

            if not updated:
                return

            with self._file_path.open(
                mode="w",
                newline="",
                encoding="utf-8-sig",
            ) as file:
                writer = csv.DictWriter(file, fieldnames=self.HEADERS)
                writer.writeheader()
                writer.writerows(rows)

    def list_completed(self) -> list[dict[str, str]]:
        """녹화가 완료된 영상 목록을 조회한다."""

        with self._lock:
            if not self._file_path.is_file():
                return []

            with self._file_path.open(
                mode="r",
                newline="",
                encoding="utf-8-sig",
            ) as file:
                reader = csv.DictReader(file)
                recordings = [
                    row for row in reader
                    if row["status"] == "completed"
                ]

        # 최근에 녹화된 영상이 먼저 나오도록 정렬
        return sorted(
            recordings,
            key=lambda item: item["started_at"],
            reverse=True,
        )

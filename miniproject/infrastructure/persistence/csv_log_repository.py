import csv
from collections.abc import Mapping
from datetime import datetime
from pathlib import Path
from threading import Lock


class CsvLogRepository:
    def __init__(self, path: Path) -> None:
        self._path = path
        self._lock = Lock()

    def append(self, timestamp: datetime, camera_name: str, counts: Mapping[str, int]) -> None:
        """Append a complete camera batch with a single UTF-8 BOM/header."""
        timestamp_text = timestamp.strftime("%Y-%m-%d %H:%M:%S")
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            with self._path.open("a", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                if file.tell() == 0:
                    writer.writerow(("시각", "카메라", "종류", "개수"))
                writer.writerows((timestamp_text, camera_name, label, count) for label, count in counts.items())

from collections.abc import Mapping
from datetime import datetime
from typing import Protocol


class LogRepository(Protocol):
    def append(self, timestamp: datetime, camera_name: str, counts: Mapping[str, int]) -> None: ...


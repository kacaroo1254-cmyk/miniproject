from typing import Protocol

from miniproject.domain.models.frame import Frame


class Recorder(Protocol):
    def write(self, frame: Frame) -> str: ...
    def close(self) -> None: ...


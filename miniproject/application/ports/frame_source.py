from typing import Protocol

from miniproject.domain.models.frame import Frame


class FrameSource(Protocol):
    def open(self) -> bool: ...
    def read(self) -> Frame | None: ...
    def close(self) -> None: ...


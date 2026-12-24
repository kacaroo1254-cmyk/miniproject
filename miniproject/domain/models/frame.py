from typing import Protocol, Self


class Frame(Protocol):
    """Image data with the shape and copy operations used by adapters."""

    @property
    def shape(self) -> tuple[int, ...]: ...

    def copy(self) -> Self: ...


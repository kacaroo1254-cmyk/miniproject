from typing import Protocol

from miniproject.domain.models.detection import Detection
from miniproject.domain.models.frame import Frame


class Detector(Protocol):
    def detect(self, frame: Frame) -> tuple[Detection, ...]: ...


from pathlib import Path
from threading import Lock

from miniproject.domain.models.detection import Detection
from miniproject.domain.models.frame import Frame


class YoloDetector:
    def __init__(self, model_path: Path) -> None:
        self._model_path = model_path
        self._model = None
        self._lock = Lock()

    def detect(self, frame: Frame) -> tuple[Detection, ...]:
        """Load the shared model lazily and detach structured CPU data."""
        with self._lock:
            if self._model is None:
                from ultralytics import YOLO

                self._model = YOLO(str(self._model_path))
            result = self._model(frame, verbose=False)[0]
            boxes = result.boxes
            if boxes is None:
                return ()
            rows = zip(boxes.xyxy.tolist(), boxes.conf.tolist(), boxes.cls.tolist(), strict=True)
            return tuple(
                Detection(result.names[int(index)], float(confidence), (x1, y1, x2, y2), int(index))
                for (x1, y1, x2, y2), confidence, index in rows
            )

import csv
import threading
import time
from collections import Counter

from ultralytics import YOLO


class ObjectDetector:
    LOG_SECONDS = 2

    def __init__(self, model_path, log_path):
        self._model = YOLO(str(model_path))
        self._model_lock = threading.Lock()
        self._log_path = log_path
        self._log_lock = threading.Lock()
        self._log_path.parent.mkdir(exist_ok=True)

    def detect(self, frame, camera_name, last_logged_at):
        with self._model_lock:
            result = self._model(frame, verbose=False)[0]

        now = time.monotonic()
        if last_logged_at is None or now - last_logged_at >= self.LOG_SECONDS:
            self._save_log(camera_name, result)
            last_logged_at = now

        return result.plot(), last_logged_at

    def _save_log(self, camera_name, result):
        counts = Counter(result.names[int(number)] for number in result.boxes.cls)
        timestamp = time.strftime("%Y-%m-%d %H:%M:%S")
        with self._log_lock:
            with self._log_path.open("a", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file)
                if file.tell() == 0:
                    writer.writerow(["시각", "카메라", "종류", "개수"])
                for label, count in counts.items():
                    writer.writerow([timestamp, camera_name, label, count])

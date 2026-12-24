import time

import cv2


class Recorder:
    FPS = 10

    def __init__(self, directory, camera_name):
        self._directory = directory
        self._camera_name = camera_name
        self._writer = None
        self._next_frame_at = 0.0
        self.file_name = ""

    def write(self, frame):
        now = time.monotonic()
        if self._writer is None:
            self._directory.mkdir(exist_ok=True)
            self.file_name = self._camera_name + "_" + time.strftime("%H%M%S") + ".mp4"
            height, width = frame.shape[:2]
            self._writer = cv2.VideoWriter(
                str(self._directory / self.file_name),
                cv2.VideoWriter_fourcc(*"mp4v"),
                self.FPS,
                (width, height),
            )
            self._next_frame_at = now

        if now - self._next_frame_at > 1:
            self._next_frame_at = now
        while now >= self._next_frame_at:
            self._writer.write(frame)
            self._next_frame_at += 1 / self.FPS

    def close(self):
        if self._writer is not None:
            self._writer.release()
            self._writer = None

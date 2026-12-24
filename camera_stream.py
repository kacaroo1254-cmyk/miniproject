import threading
import time

import cv2


class CameraStream:
    IDLE_SECONDS = 5

    def __init__(self, name, url, detector, recorder):
        self._name = name
        self._url = url
        self._detector = detector
        self._recorder = recorder
        self._condition = threading.Condition()
        self._alive = True
        self._recording = False
        self._record_file = ""
        self._viewers = 0
        self._frame_number = 0
        self._jpeg = b""

    @property
    def alive(self):
        with self._condition:
            return self._alive

    def start(self):
        threading.Thread(target=self._read_frames, daemon=True).start()

    def stop(self):
        with self._condition:
            self._alive = False
            self._recording = False
            self._condition.notify_all()

    def set_recording(self, enabled):
        with self._condition:
            self._recording = self._alive and enabled
            return self._recording

    def record_status(self):
        with self._condition:
            return {"recording": self._recording, "file": self._record_file}

    def _read_frames(self):
        capture = None
        last_active_at = time.monotonic()
        last_logged_at = None
        try:
            capture = cv2.VideoCapture(
                self._url,
                cv2.CAP_FFMPEG,
                [cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, 3000, cv2.CAP_PROP_READ_TIMEOUT_MSEC, 5000],
            )
            while capture.isOpened():
                with self._condition:
                    if not self._alive:
                        break
                    if self._viewers or self._recording:
                        last_active_at = time.monotonic()
                    elif time.monotonic() - last_active_at > self.IDLE_SECONDS:
                        self.stop()
                        break

                ok, frame = capture.read()
                if not ok:
                    break
                with self._condition:
                    if not self._alive:
                        break
                    recording = self._recording

                if recording:
                    self._recorder.write(frame)
                    with self._condition:
                        self._record_file = self._recorder.file_name
                else:
                    self._recorder.close()

                preview, last_logged_at = self._detector.detect(
                    frame, self._name, last_logged_at
                )
                encoded, buffer = cv2.imencode(".jpg", preview)
                if encoded:
                    with self._condition:
                        if not self._alive:
                            break
                        self._frame_number += 1
                        self._jpeg = buffer.tobytes()
                        self._condition.notify_all()
        finally:
            try:
                if capture is not None:
                    capture.release()
            finally:
                try:
                    self._recorder.close()
                finally:
                    self.stop()

    def watch(self):
        with self._condition:
            self._viewers += 1
        last_number = 0
        try:
            while True:
                with self._condition:
                    self._condition.wait_for(
                        lambda: self._frame_number != last_number or not self._alive
                    )
                    if self._frame_number == last_number:
                        break
                    last_number = self._frame_number
                    jpeg = self._jpeg

                length = f"Content-Length: {len(jpeg)}\r\n".encode("ascii")
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n"
                    + length
                    + b"\r\n"
                    + jpeg
                    + b"\r\n"
                )
        finally:
            with self._condition:
                self._viewers -= 1

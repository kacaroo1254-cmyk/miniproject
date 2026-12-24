import cv2

from miniproject.domain.models.frame import Frame


class OpenCVFrameSource:
    def __init__(self, url: str, open_timeout_ms: int, read_timeout_ms: int) -> None:
        self._url = url
        self._options = [
            cv2.CAP_PROP_OPEN_TIMEOUT_MSEC, open_timeout_ms,
            cv2.CAP_PROP_READ_TIMEOUT_MSEC, read_timeout_ms,
        ]
        self._capture = None

    def open(self) -> bool:
        self._capture = cv2.VideoCapture()
        return self._capture.open(self._url, cv2.CAP_FFMPEG, self._options)

    def read(self) -> Frame | None:
        if self._capture is None:
            return None
        ok, frame = self._capture.read()
        return frame if ok else None

    def close(self) -> None:
        capture, self._capture = self._capture, None
        if capture is not None:
            capture.release()

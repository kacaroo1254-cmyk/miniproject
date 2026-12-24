import cv2

from miniproject.domain.models.frame import Frame


def encode_jpeg(frame: Frame) -> bytes | None:
    ok, buffer = cv2.imencode(".jpg", frame)
    return buffer.tobytes() if ok else None

from collections.abc import Iterator

from flask import Response


def _parts(frames: Iterator[bytes]) -> Iterator[bytes]:
    try:
        for frame in frames:
            length = f"Content-Length: {len(frame)}\r\n".encode("ascii")
            yield b"--frame\r\nContent-Type: image/jpeg\r\n" + length + b"\r\n" + frame + b"\r\n"
    finally:
        close = getattr(frames, "close", None)
        if close is not None:
            close()


def mjpeg_response(frames: Iterator[bytes]) -> Response:
    return Response(_parts(frames), mimetype="multipart/x-mixed-replace; boundary=frame")

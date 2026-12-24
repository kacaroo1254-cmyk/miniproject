from flask import Blueprint, Response

from miniproject.application.services.stream_service import StreamService
from miniproject.web.routes.responses import camera_not_found
from miniproject.web.streaming.mjpeg_response import mjpeg_response


def create_streams(streams: StreamService) -> Blueprint:
    routes = Blueprint("streams", __name__)

    @routes.get("/video/<name>")
    def video(name: str) -> Response | tuple[Response, int]:
        worker = streams.open_stream(name)
        if worker is None:
            return camera_not_found()
        return mjpeg_response(worker.watch())

    return routes

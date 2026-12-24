from flask import Blueprint, Response, jsonify

from miniproject.application.services.stream_service import StreamService
from miniproject.web.routes.responses import camera_not_found, json_object


def create_recordings(streams: StreamService) -> Blueprint:
    routes = Blueprint("recordings", __name__)

    @routes.get("/api/records")
    def list_records() -> Response:
        return jsonify({
            name: {"recording": info.recording, "file": info.file}
            for name, info in streams.record_statuses().items()
        })

    @routes.post("/api/cameras/<name>/record")
    def set_record(name: str) -> tuple[Response, int]:
        recording = streams.set_recording(name, json_object().get("on") is True)
        if recording is None:
            return camera_not_found()
        return jsonify(name=name, recording=recording), 200

    return routes

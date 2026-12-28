from flask import Blueprint, Response, jsonify

from miniproject.application.services.camera_query_service import CameraQueryService
from miniproject.application.services.camera_registry import CameraStorageError
from miniproject.application.services.stream_service import StreamService
from miniproject.web.routes.responses import camera_not_found, json_object


def create_cameras(queries: CameraQueryService, streams: StreamService) -> Blueprint:
    routes = Blueprint("cameras", __name__)

    @routes.app_errorhandler(CameraStorageError)
    def storage_error(error: CameraStorageError) -> tuple[Response, int]:
        return jsonify(error="카메라 정보를 저장할 수 없습니다."), 503

    @routes.get("/api/cameras")
    def list_cameras() -> Response:
        return jsonify(queries.names())

    @routes.post("/api/cameras")
    def add_camera() -> tuple[Response, int]:
        data = json_object()
        try:
            camera = streams.add(str(data.get("name", "")).strip(), str(data.get("address", "")).strip())
        except ValueError as error:
            return jsonify(error=str(error)), 400
        return jsonify(name=camera.name, address=camera.address), 201

    @routes.delete("/api/cameras/<name>")
    def delete_camera(name: str) -> tuple[Response, int]:
        if not streams.remove(name):
            return camera_not_found()
        return jsonify(name=name), 200

    return routes

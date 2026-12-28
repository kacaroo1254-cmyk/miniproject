from flask import Blueprint, Response, jsonify, render_template

from miniproject.application.services.camera_rename_service import (
    CameraNameConflict,
    CameraRenameService,
    CameraRenameUnavailable,
)
from miniproject.web.routes.responses import camera_not_found, json_object


def create_camera_rename(service: CameraRenameService) -> Blueprint:
    routes = Blueprint("camera_rename", __name__)

    @routes.get("/cameras/rename")
    def page() -> str:
        return render_template(
            "camera_rename.html", cameras=service.targets(), rename_available=service.available
        )

    @routes.patch("/api/cameras/id/<camera_id>/name")
    def rename_camera(camera_id: str) -> tuple[Response, int]:
        try:
            camera = service.rename(camera_id, json_object().get("name"))
        except CameraRenameUnavailable:
            return jsonify(error="현재 카메라 이름을 저장할 수 없습니다."), 503
        except CameraNameConflict:
            return jsonify(error="이미 사용 중인 이름입니다."), 409
        except ValueError as error:
            return jsonify(error=str(error)), 400
        if camera is None:
            return camera_not_found()
        return jsonify(camera_id=camera.camera_id, name=camera.name), 200

    return routes

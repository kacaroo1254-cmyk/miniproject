from flask import Response, jsonify, request


def json_object() -> dict[str, object]:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def camera_not_found() -> tuple[Response, int]:
    return jsonify(error="등록되지 않은 카메라입니다."), 404

from flask import Blueprint, Response, jsonify, render_template, request


def _json_object():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def _camera_not_found():
    return jsonify(error="등록되지 않은 카메라입니다."), 404


def create_routes(cameras):
    routes = Blueprint("cameras", __name__)

    @routes.route("/")
    def home():
        return render_template("multi_rec.html")

    @routes.route("/api/cameras", methods=["GET"])
    def list_cameras():
        return jsonify(cameras.names())

    @routes.route("/api/cameras", methods=["POST"])
    def add_camera():
        data = _json_object()
        name = str(data.get("name", "")).strip()
        address = str(data.get("address", "")).strip()
        try:
            address = cameras.add(name, address)
        except ValueError as error:
            return jsonify(error=str(error)), 400
        return jsonify(name=name, address=address), 201

    @routes.route("/api/cameras/<name>", methods=["DELETE"])
    def delete_camera(name):
        if not cameras.remove(name):
            return _camera_not_found()
        return jsonify(name=name), 200

    @routes.route("/api/records")
    def list_records():
        return jsonify(cameras.record_statuses())

    @routes.route("/api/cameras/<name>/record", methods=["POST"])
    def set_record(name):
        recording = cameras.set_recording(name, _json_object().get("on") is True)
        if recording is None:
            return _camera_not_found()
        return jsonify(name=name, recording=recording), 200

    @routes.route("/video/<name>")
    def video(name):
        stream = cameras.open_stream(name)
        if stream is None:
            return _camera_not_found()
        return Response(stream.watch(), mimetype="multipart/x-mixed-replace; boundary=frame")

    return routes

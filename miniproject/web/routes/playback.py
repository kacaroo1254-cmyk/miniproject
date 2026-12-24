from flask import Blueprint, Response, abort, jsonify, render_template, send_file

from miniproject.application.services.playback_service import PlaybackService


def create_playback(playback: PlaybackService) -> Blueprint:
    routes = Blueprint("playback", __name__)

    # 녹화 영상 재생 페이지
    @routes.get("/playback")
    def playback_page():
        return render_template("playback.html")

    # 녹화 영상 목록 조회
    @routes.get("/api/playback/recordings")
    def list_recordings() -> Response:
        return jsonify(playback.list_recordings())

    # 선택한 MP4 영상 전달
    @routes.get("/api/playback/recordings/<file_name>")
    def play_recording(file_name: str):
        path = playback.get_recording(file_name)

        if path is None:
            abort(404)

        return send_file(
            path,
            mimetype="video/mp4",
            as_attachment=False,
            conditional=True
        )

    return routes
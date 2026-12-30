from flask import Blueprint, Response, abort, jsonify, render_template, send_file

from miniproject.application.services.playback_service import PlaybackService
from miniproject.application.services.stream_service import StreamService


def create_playback(playback: PlaybackService, streams: StreamService) -> Blueprint:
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

    @routes.delete("/api/playback/recordings/<file_name>")
    def delete_recording(file_name: str):
        if any(info.recording and info.file == file_name
               for info in streams.record_statuses().values()):
            return jsonify(error="녹화를 종료한 뒤 삭제해주세요."), 409

        try:
            playback.delete_recording(file_name)
        except FileNotFoundError:
            return jsonify(error="영상 파일을 찾을 수 없습니다."), 404
        except PermissionError:
            return jsonify(error="영상 파일이 사용 중이거나 삭제 권한이 없습니다."), 409
        except OSError:
            return jsonify(error="영상 파일을 삭제하지 못했습니다."), 500

        return "", 204

    return routes

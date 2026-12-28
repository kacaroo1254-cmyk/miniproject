"""카메라 상태 조회와 수동 재연결을 위한 Flask 라우트를 정의합니다."""
from flask import Blueprint, Response, jsonify

from miniproject.application.services.monitoring_service import MonitoringService

def create_monitoring(monitoring: MonitoringService) -> Blueprint:
    """모니터링 서비스에 연결된 조회·재연결 라우트 묶음을 반환합니다."""
    routes = Blueprint("monitoring", __name__)

    @routes.get("/api/monitoring/cameras")
    def list_cameras() -> Response:
        """카메라 ID별 이름, 상태, ISO 8601 형식의 변경 시각, 사유를 JSON으로 반환합니다."""
        result = {}

        for camera_id,(name,status) in monitoring.connection_statuses().items():
            result[camera_id] = {
                "name": name,
                "state": status.state.value,
                "changed_at": status.changed_at.isoformat(),
                "reason": status.reason,
            }
        return jsonify(result)

    @routes.post("/api/monitoring/cameras/<camera_id>/reconnect")
    def reconnect_camera(camera_id: str) ->tuple[Response, int]:
        """카메라 ID로 재연결을 요청하고 접수 시 202, 대상이 없으면 404를 반환합니다."""
        if not monitoring.reconnect(camera_id):
            return jsonify(error="등록되지 않으 카메라입니다."),404

        return jsonify(accepted=True), 202

    return routes

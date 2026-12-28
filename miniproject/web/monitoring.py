"""카메라 연결 상태를 JSON으로 제공하는 Flask 라우트를 정의합니다."""
from flask import Blueprint, Response, jsonify

from miniproject.application.services.monitoring_service import MonitoringService

def create_monitoring(monitoring: MonitoringService) -> Blueprint:
    """연결 상태 조회 서비스를 받아 모니터링 라우트가 등록된 블루프린트를 반환합니다."""
    routes = Blueprint("monitoring", __name__)

    @routes.get("/api/monitoring/cameras")
    def list_cameras() -> Response:
        """카메라 ID별 연결 상태, ISO 8601 형식의 상태 변경 시각, 사유를 JSON으로 반환합니다."""
        result = {}

        for camera_id,(name,status) in monitoring.connection_statuses().items():
            result[camera_id] = {
                "name": name,
                "state": status.state.value,
                "changed_at": status.changed_at.isoformat(),
                "reason": status.reason,
            }
        return jsonify(result)

    return routes

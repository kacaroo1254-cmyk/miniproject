"""카메라 연결 상태 조회와 수동 재연결 요청을 연결합니다."""

from miniproject.application.services.camera_query_service import CameraQueryService
from miniproject.application.services.stream_service import StreamService
from miniproject.domain.models.connection_status import ConnectionStatus


class MonitoringService:
    """등록된 카메라들의 현재 연결 상태를 카메라 ID별로 모읍니다."""

    def __init__(self, queries: CameraQueryService, streams: StreamService) -> None:
        """카메라 목록과 연결 상태를 조회하는 서비스 객체를 받습니다."""
        self._queries = queries
        self._streams = streams

    def connection_statuses(self) -> dict[str,tuple[str, ConnectionStatus]]:
        """카메라 ID별로 표시 이름과 현재 연결 상태를 묶어 반환합니다."""
        statuses = {}

        # 조회를 시작할 때 등록된 카메라 목록을 가져옵니다.
        for camera in self._queries.snapshot():
            status = self._streams.connection_status(camera.camera_id)

            # 목록을 가져온 뒤 삭제된 카메라는 조회 결과가 None일 수 있습니다.
            if status is not None:
                statuses[camera.camera_id] = (camera.name, status)

        return statuses

    def reconnect(self, camera_id: str) -> bool:
        """카메라 ID로 재연결을 요청하고 스트림 서비스의 접수 결과를 반환합니다."""
        return self._streams.reconnect(camera_id)
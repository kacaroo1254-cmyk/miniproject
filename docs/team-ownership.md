# 팀 담당 경계

| ID / 담당 | 주요 변경 경로 | 기존 기반과 통합 지점 |
| --- | --- | --- |
| 01·02 / 미정 | application/services/camera_query_service.py, web/routes/camera_queries.py, dashboard.js, camera_summary.html, camera_detail.html | 등록 스냅샷·ID 조회, 기존 카메라 목록, 템플릿과 공통 API 클라이언트 |
| 03 / 재선 | domain/policies/event_logging_policy.py, application/services/event_logging_service.py, infrastructure/persistence/csv_event_log_repository.py | 공통 FramePipeline의 탐지 결과와 상태 전이. LoggingService와 별도 인스턴스·파일 |
| 04 / 예은 | application/services/frame_pipeline.py와 관련 포트 | 참조 비교 후 확정. APP2 파이프라인 및 기존 API에 대한 통합 검토 |
| 05 / 현진 | playback_service.py, file_recording_repository.py, web/routes/playback.py, recordings.html, playback.js | 설정의 녹화 디렉터리, 파일 상태 모델과 재생 가능 포맷 |
| 06 / 우영 | monitoring_service.py, reconnect_policy.py, web/routes/monitoring.py, camera_status.html, monitoring.js | ConnectionStatus와 StreamService. 시작/정지 경합 및 재시도 계약 |
| 07 / 추후 배정 | error_log_service.py, csv_error_log_repository.py, web/routes/error_logs.py, error_logs.html, error_logs.js | 연결 및 처리 실패의 공개 가능한 코드와 시각, 별도 CSV |
| 08 / 경민 | camera_rename_service.py, web/routes/camera_rename.py, camera_rename.html, camera_rename.js | CameraRegistry 이름 인덱스와 불변 ID. 활성 worker의 Camera 스냅샷에 이름을 전달하는 경계와 녹화 시작 시점 이름 확정 |

제안 브랜치, 인수 기준 및 상태는 [로드맵](feature-roadmap.md), 요청·응답 계약은 [API 계약](api-contracts.md)을 함께 본다. app_factory.py, config.py, camera_registry.py, frame_pipeline.py, Blueprint 연결, main.js와 대시보드 템플릿의 변경은 별도 커밋으로 분리해 통합 담당자가 검토한다. tests/fakes/media.py와 HTTP/프레임 계약 테스트를 기능별 회귀 테스트에 재사용한다.

기반 PR을 dev에서 검토한 뒤 각 담당자가 기존 기능 브랜치에 반영한다. 원격 dev가 기준 커밋인 상황에서는 기존 브랜치에 독자 커밋이 없었으나 작업 직전에 재확인한다. 03은 기존 detector.py에 정책을 추가하기 전에 frame_pipeline.py와 logging_service.py의 경계를 확인한다. 05는 recorder.py의 변경을 OpenCVRecorder 및 후속 저장소로 옮긴다. 06은 camera_stream.py의 제어 로직을 stream_worker.py와 stream_service.py 경계에 맞춘다. 08은 이름 기반 CameraRegistry 수정 내역을 ID 인덱스와 이름 매핑에 맞춘다. UI 변경은 기존 템플릿 스크립트 대신 web/static/js와 후속 컴포넌트에 적용한다.

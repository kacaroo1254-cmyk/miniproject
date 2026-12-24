# 리팩터링 결과

작업 브랜치는 refactor/oop-architecture, 기준은 원격 dev의 155cd525다. 원격 feature/event-logging과 다른 기능 브랜치의 미통합 기능을 확인했으며, 조건 이벤트 구현은 기준에 없었다. 기존 워크트리의 uv.lock과 브랜치는 별도로 보존했다.

## 변경 구조

~~~text
app.py
miniproject/
  app_factory.py, config.py
  domain/{models,policies}
  application/{ports,services}
  infrastructure/{camera,detection,persistence,recording,streaming}
  web/{routes,streaming,templates,static}
tests/{fakes,integration,unit}
docs/
README.md
~~~

| 기존 파일 | 신규 위치와 책임 |
| --- | --- |
| app.py | 루트 app.py는 실행 진입점, app_factory.py는 의존성 조립, config.py는 경로와 타임아웃 |
| camera_registry.py | application/services/camera_registry.py, camera_query_service.py, stream_service.py. 이름 인덱스, 조회, 워커 생명주기 분리 |
| camera_stream.py | stream_worker.py와 frame_pipeline.py, infrastructure/camera/opencv_frame_source.py, infrastructure/streaming/jpeg_encoder.py, web/streaming/mjpeg_response.py |
| detector.py | infrastructure/detection/yolo_detector.py와 detection_renderer.py, application/services/logging_service.py, infrastructure/persistence/csv_log_repository.py |
| recorder.py | application/services/recording_service.py와 infrastructure/recording/opencv_recorder.py |
| routes.py | web/routes 아래 홈, 카메라, 영상, 녹화 Blueprint |
| templates/multi_rec.html | web/templates/multi_rec.html, web/static/css, web/static/js |

단일 책임 원칙(SRP)은 장치 I/O, 프레임 처리, 저장과 화면의 변경을 분리한다. 개방-폐쇄 원칙(OCP)은 포트와 프레임 처리 경계에서 후속 정책 및 어댑터를 합성해 적용한다. 리스코프 치환 원칙(LSP)과 인터페이스 분리 원칙(ISP)은 장치별 작은 계약을 지키는 테스트 대역으로 확인한다. 의존성 역전 원칙(DIP)은 Application이 포트에 의존하고 구체 객체를 App Factory에서 주입하도록 적용했다.

기존 일곱 경로, JSON/상태 코드, 탐지 CSV 헤더와 UTF-8 BOM, MJPEG 헤더, MP4 원본 녹화, Python 실행 포트를 유지했다. 첫 추론에서 모델을 로드하며 상대 로그 경로는 프로젝트 루트 기준으로 정규화했다. 주소 교체 뒤 새 연결은 이전 캡처의 종료를 기다린다. 삭제 응답도 현재 워커의 자원 해제를 기다리므로 장치 읽기/추론이 끝날 때까지 지연될 수 있다. 기존 파일명과 같은 초에 재녹화하면 접미사를 붙여 파일 덮어쓰기를 방지한다.

## 검증

| 검증 | 결과 |
| --- | --- |
| 구조 변경 전 python -m pytest -q | 기존 HTTP 계약 1개 통과 |
| python -m pytest -q -p no:cacheprovider --basetemp .venv/pytest-release | 20개 통과. HTTP, MJPEG, 공유 워커와 주소 교체, 삭제·종료·실패, 카메라 상태, 캡처·녹화·CSV, 실제 로컬 MP4/JPEG |
| python -m compileall -q app.py miniproject tests | 통과 |
| node --check | JavaScript 모듈 4개 통과 |
| 실제 YOLO26n | 공식 모델 가중치로 빈 영상 추론, 예시 박스 렌더링 성공 |
| python app.py | 포트 5050에서 대시보드와 카메라 목록 GET 200 |
| git check-ignore / git diff --check | 모델·로그·영상·가상환경 제외 확인, 변경 공백 검사 통과 |

테스트 환경은 Windows, Python 3.14.7이다. 실제 카메라 연결 정보가 없어 물리 장비의 단일·복수 영상과 현장 CSV 기록은 확인하지 못했다. 생성한 MP4를 OpenCV로 디코딩했으며 브라우저 mp4v 재생과 실제 버튼 사용성은 수동 확인 항목이다. 배포에서 여러 프로세스가 재사용하는 영속 레지스트리 및 파일 잠금은 별도 요구사항이다.

## 커밋 단계

- f74ba25 — 기준 분석과 기존 HTTP 회귀 테스트
- 6791f38 — 설정, 카메라 ID 및 도메인 모델, 애플리케이션 포트
- 3306835 — 영상 워커, 프레임 파이프라인 및 장치·탐지·저장 어댑터
- 37a0f09 — Flask 조립, Blueprint·정적 파일 분리, 기존 구현 제거
- 마지막 커밋 — 테스트 대역, 단위/통합 테스트, 팀 계약과 실행 문서

기반 검토 후 01·02, 03, 05, 06, 08을 기능별로 진행할 수 있다. 08은 워커의 고정 ID를 유지한 채 프레임/녹화에 표시 이름을 전달하는 계약을 먼저 검토한다. 공통 조립 파일과 데이터 계약을 바꾸는 경우 별도 커밋으로 검토한다. 04의 D55_APP4 참조는 기준 저장소에서 확인되지 않아 참조 확보와 차이 분석이 필요하다. 07은 담당·일정과 오류 기록 계약이 미정이다. 상세 인수 조건과 미확정 정책은 로드맵과 API 계약을 참조한다.

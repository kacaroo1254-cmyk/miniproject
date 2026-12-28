# 아키텍처

Web은 Blueprint, HTTP 변환 및 정적 화면을 소유한다. Application은 등록 데이터 조회, 워커 제어, 프레임 처리 순서를 관리한다. Domain은 카메라, 녹화, 탐지, 연결 상태와 검증 정책을 표현한다. Infrastructure는 카메라, 모델, 인코더, 녹화 파일과 CSV를 다룬다. App Factory에서 실제 구현과 테스트 대역을 조립한다.

~~~mermaid
classDiagram
    AppFactory --> StreamService
    AppFactory --> CameraQueryService
    CameraQueryService --> CameraRegistry
    StreamService --> CameraRegistry
    StreamService --> StreamWorker
    StreamWorker --> FrameSource
    StreamWorker --> FramePipeline
    StreamWorker --> RecordingService
    FramePipeline --> Detector
    FramePipeline --> LoggingService
    RecordingService --> Recorder
    LoggingService --> LogRepository
    OpenCVFrameSource ..|> FrameSource
    YoloDetector ..|> Detector
    OpenCVRecorder ..|> Recorder
    CsvLogRepository ..|> LogRepository
~~~

## 프레임과 자원

~~~mermaid
sequenceDiagram
    participant W as 카메라 워커
    participant C as 캡처 포트
    participant R as 녹화 서비스
    participant D as 공유 탐지기
    participant L as 주기 로그
    participant V as 렌더링과 JPEG
    participant H as MJPEG 응답
    W->>C: 프레임 읽기
    W->>R: 원본 프레임 전달
    W->>D: 공유 모델로 추론
    D-->>W: 구조화된 탐지 결과
    W->>L: 카메라와 탐지 집계 전달
    W->>V: 박스 렌더링 후 JPEG 인코딩
    V-->>W: JPEG 바이트
    W-->>H: 최신 프레임 알림
~~~

카메라별 워커는 캡처와 VideoWriter를 단독 소유한다. 시청자는 Condition에서 새 프레임을 기다리고 연결 종료 시 구독을 해제한다. 네트워크 읽기, 추론, 인코딩, 영상 파일 I/O는 서비스나 Condition의 잠금 바깥에서 실행한다. 모델 잠금과 CSV 잠금은 각각 해당 자원에만 적용된다. 주소 변경 또는 삭제는 이전 워커를 정지시키며, 동일 카메라에 대한 후속 연결은 자원 해제를 기다린다.

단일 Flask 프로세스에서 카메라 등록·수정·삭제를 순서대로 처리한다. 레지스트리는 잠금 안에서 `data/cameras.json`을 원자적으로 교체한 뒤 메모리 인덱스를 갱신한다. 재시작 시 ID, 이름, 주소를 복원한다. 이름과 주소를 바꿀 때는 ID를 유지하고 삭제 후 재등록할 때 새 ID를 발급한다.

이름 변경 후에도 현재 워커와 녹화 파일은 유지한다. 다음 녹화는 시작 시점의 이름을 사용한다. 이전 CSV 행, 사진 메타데이터와 MP4 파일명은 기록 당시의 이름을 유지한다.

| 상태 | 전이 조건 |
| --- | --- |
| registered | 등록 직후 또는 주소 변경 후 |
| connecting | 캡처를 여는 중 |
| connected | 소스 열기 성공 |
| idle | 시청과 녹화가 없는 상태가 5초 초과 |
| disconnected | 소스 열기 실패, 읽기 실패, 처리 예외 |
| stopped | 삭제, 주소 교체 또는 서비스 종료 요청 |

발생 시각은 벽시계(wall clock), 유휴 및 주기 판정은 단조 시계(monotonic clock)를 사용한다. 현재는 실제 관측 결과만 저장하며 자동 재연결 정책은 06에서 합의한다. 예상 원인은 open_failed, read_failed, worker_failed다. 오류 로그에는 카메라 ID만 기록하고 상태 조회용 공개 API는 후속 기능에서 결정한다.

## 저장 계약

detections.csv는 UTF-8 BOM과 시각,카메라,종류,개수 헤더를 사용한다. 기존과 같이 각 워커의 첫 처리 프레임과 이후 2초 간격에 집계한다. 한 프로세스의 한 앱에서 CSV 저장소를 공유하고 배치 단위로 잠근다. 향후 events.csv와 errors.csv는 별도 저장소를 조립하며 동일한 단일 프로세스 쓰기 계약을 적용한다. 파일당 다중 프로세스 동시 쓰기는 별도 합의가 필요하다.

녹화는 원본, MP4(mp4v), 10 FPS이며 파일명은 이름_HHMMSS.mp4다. 같은 파일명이 이미 존재할 경우 숫자 접미사로 덮어쓰기를 방지한다. RecordingInfo의 file은 현재 파일명으로, 후속 재생 기능은 별도 저장소에서 공개 파일 ID를 정의한다.

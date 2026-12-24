# 리팩터링 계획

기준은 원격 dev의 155cd525d30458e83c90f925de058899cb30a32f다. 원격 feature/event-logging도 동일하고 다른 원격 기능 브랜치에 dev 미통합 커밋이 없다. 기존 워크트리의 uv.lock은 별도 보존한다.

기존 흐름은 루트 app.py가 모델을 즉시 생성하고 routes.py가 등록/스트림/녹화를 CameraRegistry에 위임한다. CameraRegistry는 이름별 주소와 worker를 관리한다. CameraStream은 OpenCV 연결, 추론, JPEG, 녹화, MJPEG와 스레드 상태를 소유한다. detector.py가 공유 모델 잠금과 CSV 잠금을 관리한다. 템플릿이 CSS, 화면 상태와 fetch를 함께 관리한다.

1. Flask test_client로 기존 HTTP 계약을 고정한다.
2. 카메라 ID와 표시 이름을 분리하고 카메라별 worker 및 Condition의 소유권을 정의한다.
3. 주입 가능한 포트로 캡처, 탐지, 미리보기, 녹화, CSV를 조립한다.
4. Blueprint와 정적 파일을 분리하고 원본 경로, 데이터 형식과 외관을 검증한다.
5. 기능별 인수 조건, 이전 경로와 공유 변경점을 기록한다.

기존 경계는 연결 3초, 읽기 5초, 유휴 5초, 기록 간격 2초, 녹화 10 FPS다. 모델은 처음 추론할 때 로드한다. 카메라 주소 교체는 이전 worker가 자원을 해제한 뒤 새 worker가 연결하도록 한다. 원격에 APP4 참조가 없어 해당 통합의 범위는 참조 확보 후 결정한다.


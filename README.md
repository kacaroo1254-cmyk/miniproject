# Miniproject

Flask와 OpenCV로 사설 네트워크의 카메라를 등록하고, 여러 영상을 보면서 YOLO26으로 객체를 탐지하는 서비스다. 브라우저에서 녹화를 시작하거나 정지할 수 있다.

## 실행

Python 3.14 이상이 필요하다. Windows PowerShell에서 저장소 루트로 이동한 뒤 실행한다.

~~~powershell
py -3.14 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
~~~

[대시보드](http://localhost:5050/)에서 카메라 이름과 사설 IP를 등록한다. 주소에 경로가 없으면 /stream을 사용한다. 예를 들어 192.168.0.50:8080/video는 명시한 경로를 사용한다. 서버는 기존과 같이 0.0.0.0:5050에서 실행된다.

첫 추론에 YOLO26 가중치가 필요하다. 프로젝트 루트에 yolo26n.pt를 두면 로컬 파일을 사용하며, 파일이 없으면 Ultralytics가 처음 사용할 때 다운로드를 시도한다. 카메라 프레임이 들어오면 logs/detections.csv에 탐지 집계가 기록되고, 녹화하면 recordings/에 MP4가 생성된다. 이 경로들은 프로젝트 루트 기준이다.

## 검증

~~~powershell
.\.venv\Scripts\python.exe -m pip install pytest
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m compileall -q app.py miniproject tests
~~~

테스트는 카메라 대신 공유 테스트 대역(fake)을 사용한다. MP4/JPEG 테스트는 OpenCV의 로컬 코덱을 사용하며, HTTP 테스트에는 카메라와 모델 다운로드가 필요하지 않다.

- [아키텍처](docs/architecture.md)
- [API 계약](docs/api-contracts.md)
- [기능 로드맵](docs/feature-roadmap.md)
- [팀 담당 경계](docs/team-ownership.md)
- [리팩터링 결과](docs/refactoring-report.md)

# API 계약

## 현재 제공되는 경로

| 메서드와 경로 | 요청 예시 | 성공 상태와 응답 예시 | 오류 |
| --- | --- | --- | --- |
| GET / | 없음 | 200, HTML | — |
| GET /api/cameras | 없음 | 200, ["A","B"] | — |
| GET /cameras/rename | 없음 | 200, 이름 변경 화면 | — |
| PATCH /api/cameras/id/<camera_id>/name | {"name":"B"} | 200, {"camera_id":"id","name":"B"} | 잘못된 이름 400, 미등록 404, 중복 409, 저장 실패 503 |
| POST /api/cameras | {"name":"A","address":"http://10.0.0.2/"} | 201, {"name":"A","address":"10.0.0.2"} | 400, {"error":"이름은 글자와 숫자만 1~20자입니다."} 또는 주소 오류 |
| DELETE /api/cameras/<name> | 없음 | 200, {"name":"A"} | 404 |
| GET /api/records | 없음 | 200, {"A":{"recording":false,"file":"A_120000.mp4"}} | — |
| POST /api/cameras/<name>/record | {"on":true} | 200, {"name":"A","recording":true} | 404 |
| GET /video/<name> | 없음 | 200, multipart/x-mixed-replace; boundary=frame | 미등록 404 |

이름 기반 404 응답은 {"error":"등록되지 않은 카메라입니다."}다. POST 녹화는 JSON 불리언 true일 때만 활성화한다. 영상 응답의 각 조각은 --frame, Content-Type: image/jpeg, Content-Length, JPEG 바이트를 CRLF 경계로 전송한다. 미등록 카메라와 연결에 실패한 등록 카메라는 구분된다. 후자는 200 스트림이 프레임 없이 끝날 수 있다.

## 후속 제안 계약

아래 경로는 리뷰 후 담당 브랜치에서 구현한다. 상태 코드와 상세 필드는 제안 단계다.

| ID | 담당 경계 | 메서드와 경로 | 요청·응답 및 오류 예시 |
| --- | --- | --- | --- |
| 01 | 미정, camera-dashboard | GET /api/cameras/summary | 200, {"registered_count":0} |
| 02 | 미정, camera-dashboard | GET /api/cameras/id/<camera_id> | 200, {"camera_id":"id","name":"A","address":"10.0.0.2"}, 삭제·미등록 404 |
| 03 | 재선, event-logging | 내부 프레임 계약 | Camera, Detection 목록, 단조 시간. 설정과 CSV 컬럼 합의 필요 |
| 04 | 예은, app4-integration | 참조 분석 후 확정 | 기존 API와 프레임 흐름 호환 점검 |
| 05 | 현진, video-playback | GET /api/recordings | 200, [{"recording_id":"id","name":"A_120000.mp4","status":"completed"}], 빈 목록 [] |
| 05 | 현진, video-playback | GET /api/recordings/<recording_id>/video | 허용 완료 파일 200/206, 미등록 404, 만족할 수 없는 Range 416 |
| 06 | 우영, camera-connection-monitoring | GET /api/monitoring/cameras | 200, {"id":{"state":"disconnected","changed_at":"2026-12-24T12:00:00","reason":"read_failed"}} |
| 06 | 우영, camera-connection-monitoring | POST /api/monitoring/cameras/<camera_id>/reconnect | 202, {"accepted":true}, 미등록 404. 자동/수동 범위 및 중복 응답 합의 필요 |
| 07 | 추후 배정, error-log-viewer | GET /api/logs/errors | 200, [{"occurred_at":"2026-12-24T12:00:00","camera_id":"id","code":"read_failed","message":"영상 읽기 실패"}], 빈 목록 [] |

현재 공유 모델은 UUID 기반 camera_id, 변경 가능한 표시 name, 정규화 address를 제공한다. Detection의 bbox는 픽셀 좌표 (x1,y1,x2,y2)이고 confidence는 0부터 1까지다. 기존 CSV 헤더는 유지하고 신규 로그는 필요 시 ID와 기록 시점 이름을 함께 저장한다. 공개 파일 ID와 상태 조합, 오류 코드, 시각 직렬화의 시간대는 담당자 합의가 필요하다.

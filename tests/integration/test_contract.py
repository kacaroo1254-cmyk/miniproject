from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from miniproject.app_factory import create_app
from miniproject.config import Settings


@pytest.fixture
def client(tmp_path):
    app = create_app(Settings(tmp_path))
    yield app.test_client()
    app.extensions["camera_streams"].close()


def test_existing_http_contract(client):
    home = client.get("/")
    assert home.status_code == 200
    assert b'/static/js/main.js' in home.data
    assert client.get("/static/css/dashboard.css").status_code == 200
    assert client.get("/api/cameras").json == []
    assert client.get("/api/records").json == {}
    assert client.post("/api/cameras", json=[]).status_code == 400
    assert client.post("/api/cameras", json={"name": "A", "address": "8.8.8.8"}).json == {
        "error": "192.168.0.23 같은 내부(사설) IP 만 등록합니다."
    }
    for name in ("B", "A"):
        response = client.post("/api/cameras", json={"name": name, "address": " http://192.168.1.2:80/live/ "})
        assert response.status_code == 201
        assert response.json == {"name": name, "address": "192.168.1.2:80/live"}
    assert client.get("/api/cameras").json == ["A", "B"]
    assert client.get("/api/records").json["A"] == {"recording": False, "file": ""}
    assert client.post("/api/cameras", json={"name": "A", "address": "10.0.0.2"}).status_code == 201
    assert client.delete("/api/cameras/A").json == {"name": "A"}
    for response in (
        client.delete("/api/cameras/A"),
        client.get("/video/A"),
        client.post("/api/cameras/A/record", json={"on": True}),
    ):
        assert response.status_code == 404
        assert response.json == {"error": "등록되지 않은 카메라입니다."}


def test_create_app_requires_keyword_dependencies(tmp_path):
    with pytest.raises(TypeError):
        create_app(Settings(tmp_path), None)


@pytest.fixture
def registered_cameras(client):
    for name, address in (("A", "10.0.0.1"), ("B", "10.0.0.2")):
        assert client.post("/api/cameras", json={"name": name, "address": address}).status_code == 201
    return client.application.extensions["camera_queries"], client.application.extensions["camera_streams"]


def test_rename_persists_in_shared_registry(client, registered_cameras):
    queries, streams = registered_cameras
    original = queries.snapshot()[0]
    assert 'href="/cameras/rename"' in client.get("/").get_data(as_text=True)
    page = client.get("/cameras/rename").get_data(as_text=True)
    assert f'value="{original.camera_id}">A</option>' in page
    assert 'type="submit">저장</button>' in page
    url = f"/api/cameras/id/{original.camera_id}/name"
    response = client.patch(url, json={"name": "  새이름1  "})
    assert response.status_code == 200
    assert response.json == {"camera_id": original.camera_id, "name": "새이름1"}
    renamed = queries.by_id(original.camera_id)
    assert renamed.name == "새이름1" and renamed.address == original.address
    assert client.get("/api/cameras").json == ["B", "새이름1"]
    assert client.get("/api/records").json == {
        "B": {"recording": False, "file": ""}, "새이름1": {"recording": False, "file": ""}
    }
    assert streams.record_statuses()["새이름1"].camera_id == original.camera_id
    assert client.patch(url, json={"name": "새이름1"}).status_code == 200
    assert client.delete("/api/cameras/A").status_code == 404
    page = client.get("/cameras/rename").get_data(as_text=True)
    assert f'value="{original.camera_id}">새이름1</option>' in page
    assert client.delete("/api/cameras/새이름1").status_code == 200
    assert queries.by_id(original.camera_id) is None


def test_rename_duplicate_name(client, registered_cameras):
    queries, _ = registered_cameras
    before = queries.snapshot()
    response = client.patch(f"/api/cameras/id/{before[0].camera_id}/name", json={"name": "B"})
    assert response.status_code == 409
    assert response.json == {"error": "이미 사용 중인 이름입니다."}
    assert queries.snapshot() == before


def test_failed_save_keeps_previous_camera_and_allows_retry(client, registered_cameras,
                                                            tmp_path, monkeypatch):
    queries, _ = registered_cameras
    before = queries.snapshot()
    path = Settings(tmp_path).camera_registry_path
    saved = path.read_bytes()
    url = f"/api/cameras/id/{before[0].camera_id}/name"

    def fail_replace(source, destination):
        raise OSError("storage unavailable")

    with monkeypatch.context() as patch:
        patch.setattr("miniproject.infrastructure.persistence.json_camera_repository.os.replace",
                      fail_replace)
        response = client.patch(url, json={"name": "C"})
    assert response.status_code == 503
    assert queries.snapshot() == before
    assert path.read_bytes() == saved
    assert list(path.parent.iterdir()) == [path]
    assert client.patch(url, json={"name": "C"}).status_code == 200
    assert queries.names() == ["B", "C"]


def test_camera_registry_survives_app_restart(tmp_path):
    settings = Settings(tmp_path)
    app = create_app(settings)
    with app.test_client() as client:
        assert client.post("/api/cameras", json={"name": "A", "address": "10.0.0.1"}).status_code == 201
        camera = app.extensions["camera_queries"].snapshot()[0]
        assert client.patch(f"/api/cameras/id/{camera.camera_id}/name",
                            json={"name": "정문1"}).status_code == 200
        assert client.post("/api/cameras", json={"name": "정문1", "address": "10.0.0.2"}).status_code == 201
    app.extensions["camera_streams"].close()

    restored = create_app(settings)
    with restored.test_client() as client:
        assert client.get("/api/cameras").json == ["정문1"]
        saved = restored.extensions["camera_queries"].by_id(camera.camera_id)
        assert saved.name == "정문1" and saved.address == "10.0.0.2"
        assert restored.extensions["camera_streams"].connection_status(camera.camera_id) is not None
        assert client.delete("/api/cameras/정문1").status_code == 200
    restored.extensions["camera_streams"].close()

    reopened = create_app(settings)
    with reopened.test_client() as client:
        assert client.get("/api/cameras").json == []
        assert client.post("/api/cameras", json={"name": "정문1", "address": "10.0.0.2"}).status_code == 201
        assert reopened.extensions["camera_queries"].snapshot()[0].camera_id != camera.camera_id
    reopened.extensions["camera_streams"].close()


def test_concurrent_rename_to_same_name(client, registered_cameras):
    queries, _ = registered_cameras
    before = queries.snapshot()
    barrier = Barrier(2)

    def rename(camera):
        with client.application.test_client() as concurrent_client:
            barrier.wait(timeout=5)
            response = concurrent_client.patch(
                f"/api/cameras/id/{camera.camera_id}/name", json={"name": "C"}
            )
            return camera, response.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(rename, before))

    assert sorted(status for _, status in results) == [200, 409]
    winner = next(camera for camera, status in results if status == 200)
    loser = next(camera for camera, status in results if status == 409)
    assert queries.by_id(winner.camera_id).name == "C"
    assert queries.by_id(winner.camera_id).address == winner.address
    assert queries.by_id(loser.camera_id) == loser
    assert client.get("/api/cameras").json == sorted(["C", loser.name])
    assert client.delete(f"/api/cameras/{winner.name}").status_code == 404
    assert client.post("/api/cameras", json={"name": winner.name, "address": winner.address}).status_code == 201
    assert len(queries.snapshot()) == 3


def test_rename_unknown_camera(client, registered_cameras):
    queries, _ = registered_cameras
    before = queries.snapshot()
    response = client.patch("/api/cameras/id/unknown/name", json={"name": "C"})
    assert response.status_code == 404
    assert response.json == {"error": "등록되지 않은 카메라입니다."}
    assert queries.snapshot() == before


@pytest.mark.parametrize("payload", [{}, {"name": None}, {"name": 123}, {"name": " "},
                                      {"name": "A-B"}, {"name": "a" * 21}, []])
def test_rename_invalid_input(client, registered_cameras, payload):
    queries, _ = registered_cameras
    before = queries.snapshot()
    response = client.patch(f"/api/cameras/id/{before[0].camera_id}/name", json=payload)
    assert response.status_code == 400
    assert response.json == {"error": "이름은 글자와 숫자만 1~20자입니다."}
    assert queries.snapshot() == before

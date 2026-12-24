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

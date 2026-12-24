from pathlib import Path

import pytest
from flask import Flask


@pytest.fixture
def client(tmp_path):
    try:
        from miniproject.app_factory import create_app
    except ModuleNotFoundError as exc:
        if exc.name != "miniproject":
            raise
        from camera_registry import CameraRegistry
        from routes import create_routes

        root = Path(__file__).resolve().parents[2]
        app = Flask(__name__, template_folder=str(root / "templates"))
        app.register_blueprint(create_routes(CameraRegistry(None, tmp_path)))
    else:
        app = create_app()
    return app.test_client()


def test_existing_http_contract(client):
    assert client.get("/").status_code == 200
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


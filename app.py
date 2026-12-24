from pathlib import Path

from flask import Flask

from camera_registry import CameraRegistry
from detector import ObjectDetector
from routes import create_routes


def create_app() -> Flask:
    app = Flask(__name__)
    project_dir = Path(__file__).resolve().parent
    detector = ObjectDetector(project_dir / "yolo26n.pt", Path("logs/detections.csv"))
    cameras = CameraRegistry(detector, project_dir / "recordings")
    app.register_blueprint(create_routes(cameras))
    return app


app = create_app()


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050)

import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Event

import cv2
import numpy as np
import pytest

from miniproject.app_factory import create_app
from miniproject.config import Settings
from miniproject.domain.models.connection_status import ConnectionState
from tests.fakes.media import FakeClock, FakeDetector, FakeFrame, FakeRecorder, FakeSource


@pytest.fixture
def harness(tmp_path):
    events, sources, recorders = [], [], []
    clock = FakeClock()
    detector = FakeDetector(events)

    def source_factory(camera):
        source = FakeSource()
        sources.append((camera, source))
        return source

    def recorder_factory(camera):
        recorder = FakeRecorder(events)
        recorders.append(recorder)
        return recorder

    def render(frame, detections):
        events.append(("render", detections[0].label))
        return FakeFrame("preview")

    def encode(frame):
        events.append(("encode", frame.name))
        return b"jpeg"

    app = create_app(
        Settings(tmp_path), source_factory=source_factory, recorder_factory=recorder_factory,
        detector=detector, renderer=render, encoder=encode, clock=clock,
        wall_clock=lambda: datetime(2026, 12, 24, 12),
    )
    client = app.test_client()
    assert client.post("/api/cameras", json={"name": "A", "address": "192.168.0.2"}).status_code == 201
    streams = app.extensions["camera_streams"]
    queries = app.extensions["camera_queries"]
    yield client, streams, queries, sources, recorders, events, clock, detector
    for _, source in sources:
        source.inputs.put(None)
    streams.close()


def test_http_mjpeg_shared_pipeline_and_recording(harness):
    client, streams, _, sources, recorders, events, _, _ = harness
    response = client.post("/api/cameras/A/record", json={"on": True})
    assert response.status_code == 200 and response.json == {"name": "A", "recording": True}
    worker = streams.open_stream("A")
    source = sources[0][1]
    assert source.reading.wait(2)
    source.inputs.put(FakeFrame())
    body = b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: 4\r\n\r\njpeg\r\n"
    with client.get("/video/A", buffered=False) as first:
        assert first.content_type == "multipart/x-mixed-replace; boundary=frame"
        assert next(iter(first.response)) == body
        with client.get("/video/A", buffered=False) as second:
            assert next(iter(second.response)) == body
            assert len(sources) == 1
    assert events[:4] == [("record", "raw"), ("detect", "raw"), ("render", "person"), ("encode", "preview")]
    assert client.post("/api/cameras/A/record", json={"on": 1}).json == {"name": "A", "recording": False}
    source.inputs.put(FakeFrame())
    assert recorders[0].closed.wait(2)
    assert client.get("/api/records").json == {"A": {"recording": False, "file": "A_120000.mp4"}}
    source.inputs.put(None)
    worker.join()
    assert source.closed.is_set() and not worker.accepting


def test_reregister_waits_for_prior_capture_without_blocking_queries(harness):
    client, streams, queries, sources, _, _, _, _ = harness
    prior = streams.open_stream("A")
    source = sources[0][1]
    assert source.reading.wait(2)
    camera_id = queries.snapshot()[0].camera_id
    assert client.post("/api/cameras", json={"name": "A", "address": "10.0.0.2"}).status_code == 201
    assert queries.by_id(camera_id).address == "10.0.0.2"
    assert client.get("/api/records").json == {"A": {"recording": False, "file": ""}}
    started = Event()

    def open_again():
        started.set()
        return streams.open_stream("A")

    with ThreadPoolExecutor(max_workers=2) as pool:
        first = pool.submit(open_again)
        second = pool.submit(open_again)
        assert started.wait(2)
        assert len(sources) == 1
        source.inputs.put(FakeFrame())
        replacement = first.result(timeout=2)
        assert second.result(timeout=2) is replacement
    assert source.closed.is_set()
    assert replacement is not prior and len(sources) == 2
    assert replacement.camera.camera_id == camera_id


def test_rename_keeps_active_worker_and_recording(harness):
    client, streams, queries, sources, recorders, _, _, _ = harness
    assert streams.set_recording("A", True) is True
    worker = streams.open_stream("A")
    source = sources[0][1]
    assert source.reading.wait(2)
    source.inputs.put(FakeFrame())
    frames = worker.watch()
    try:
        assert next(frames) == b"jpeg"
        camera_id = worker.camera.camera_id
        response = client.patch(f"/api/cameras/id/{camera_id}/name", json={"name": "B"})
        assert response.status_code == 200
        assert worker.camera == queries.by_id(camera_id)
        assert streams.open_stream("B") is worker
        assert streams.open_stream("A") is None
        assert streams.record_statuses()["B"].camera_name == "B"
        assert client.get("/api/records").json == {"B": {"recording": True, "file": "A_120000.mp4"}}
        assert len(sources) == len(recorders) == 1
        source.inputs.put(FakeFrame())
        assert next(frames) == b"jpeg"
        assert streams.set_recording("B", False) is False
        source.inputs.put(FakeFrame())
        assert recorders[0].closed.wait(2)
        assert next(frames) == b"jpeg"
        assert streams.set_recording("B", True) is True
        source.inputs.put(FakeFrame())
        assert next(frames) == b"jpeg"
        assert len(recorders) == 2 and len(sources) == 1
    finally:
        frames.close()


def test_delete_immediately_after_rename_stops_recording_and_releases_worker(harness):
    client, streams, queries, sources, recorders, _, _, _ = harness
    assert streams.set_recording("A", True)
    worker = streams.open_stream("A")
    source = sources[0][1]
    camera_id = worker.camera.camera_id
    frames = worker.watch()
    source.inputs.put(FakeFrame())
    assert next(frames) == b"jpeg"
    assert client.patch(f"/api/cameras/id/{camera_id}/name", json={"name": "B"}).status_code == 200
    with ThreadPoolExecutor(max_workers=1) as pool:
        deletion = pool.submit(client.delete, "/api/cameras/B")
        assert list(frames) == []
        source.inputs.put(None)
        assert deletion.result(timeout=2).status_code == 200
    assert source.closed.is_set() and recorders[0].closed.is_set()
    assert streams.connection_status(camera_id) is None
    assert queries.by_id(camera_id) is None
    assert client.get("/api/records").json == {}
    assert streams.add("B", worker.camera.address).camera_id != camera_id


def test_rename_preserves_log_and_photo_history(tmp_path, monkeypatch, request):
    photos = tmp_path / "photos"
    monkeypatch.setenv("MINIPROJECT_CAPTURE_DIR", str(photos))
    # Configure the optional photo service before the harness constructs the app.
    client, streams, _, sources, _, _, clock, _ = request.getfixturevalue("harness")
    monkeypatch.setattr("miniproject.application.services.detection_capture_service.monotonic", clock)
    worker = streams.open_stream("A")
    camera_id = worker.camera.camera_id
    source = sources[0][1]
    frames = worker.watch()
    try:
        source.inputs.put(FakeFrame())
        assert next(frames) == b"jpeg"
        assert client.patch(f"/api/cameras/id/{camera_id}/name", json={"name": "B"}).status_code == 200
        clock.now = 3
        source.inputs.put(FakeFrame())
        assert next(frames) == b"jpeg"
    finally:
        frames.close()
    with Settings(tmp_path).log_path.open(encoding="utf-8-sig", newline="") as file:
        assert [row["카메라"] for row in csv.DictReader(file)] == ["A", "B"]
    with (tmp_path / "detection_photos.csv").open(encoding="utf-8-sig", newline="") as file:
        rows = list(csv.DictReader(file))
    assert [(row["카메라ID"], row["카메라"]) for row in rows] == [(camera_id, "A"), (camera_id, "B")]
    assert all((photos / row["사진"]).is_file() for row in rows)


def test_rename_preserves_old_mp4_and_uses_new_name_for_next_recording(tmp_path):
    source = FakeSource()
    frame = np.full((32, 48, 3), (40, 80, 160), dtype=np.uint8)
    clock = FakeClock()
    settings = Settings(tmp_path)

    class Detector:
        def detect(self, frame):
            return ()

    app = create_app(
        settings, source_factory=lambda camera: source, detector=Detector(),
        renderer=lambda frame, detections: frame, encoder=lambda frame: b"jpeg",
        clock=clock, wall_clock=lambda: datetime(2026, 12, 24, 12),
    )
    streams = app.extensions["camera_streams"]
    client = app.test_client()
    frames = None
    try:
        assert client.post("/api/cameras", json={"name": "A", "address": "10.0.0.1"}).status_code == 201
        assert client.post("/api/cameras/A/record", json={"on": True}).status_code == 200
        worker = streams.open_stream("A")
        frames = worker.watch()
        source.inputs.put(frame)
        assert next(frames) == b"jpeg"
        assert client.patch(f"/api/cameras/id/{worker.camera.camera_id}/name", json={"name": "B"}).status_code == 200
        clock.now = 0.2
        source.inputs.put(frame)
        assert next(frames) == b"jpeg"
        assert client.get("/api/records").json == {"B": {"recording": True, "file": "A_120000.mp4"}}
        assert client.post("/api/cameras/B/record", json={"on": False}).status_code == 200
        source.inputs.put(frame)
        assert next(frames) == b"jpeg"
        assert client.post("/api/cameras/B/record", json={"on": True}).status_code == 200
        source.inputs.put(frame)
        assert next(frames) == b"jpeg"
        assert streams.open_stream("B") is worker
        assert client.get("/api/records").json == {"B": {"recording": True, "file": "B_120000.mp4"}}
        assert client.post("/api/cameras/B/record", json={"on": False}).status_code == 200
        source.inputs.put(frame)
        assert next(frames) == b"jpeg"
    finally:
        if frames is not None:
            frames.close()
        source.inputs.put(None)
        streams.close()

    files = sorted(settings.recording_directory.glob("*.mp4"))
    assert [path.name for path in files] == ["A_120000.mp4", "B_120000.mp4"]
    for path in files:
        capture = cv2.VideoCapture(str(path))
        try:
            assert capture.isOpened()
            success, decoded = capture.read()
            assert success and decoded.shape == frame.shape
        finally:
            capture.release()
    assert {item["file"] for item in app.extensions["playback_service"].list_recordings()} == {
        "A_120000.mp4", "B_120000.mp4"
    }


@pytest.mark.parametrize("failure", ["read_failed", "worker_failed", "idle"])
def test_failure_and_idle_cleanup(harness, failure):
    _, streams, _, sources, recorders, _, clock, detector = harness
    worker = streams.open_stream("A")
    source = sources[0][1]
    assert source.reading.wait(2)
    if failure == "read_failed":
        source.inputs.put(None)
    if failure == "worker_failed":
        detector.error = RuntimeError("test")
        source.inputs.put(FakeFrame())
    if failure == "idle":
        clock.now = 5
        source.inputs.put(FakeFrame())
        source.reads.get(timeout=2)
        source.reads.get(timeout=2)
        clock.now = 5.001
        source.inputs.put(FakeFrame())
    assert source.closed.wait(2)
    worker.join()
    assert recorders[0].closed.is_set()
    status = streams.connection_status(worker.camera.camera_id)
    if failure == "idle":
        assert status.state is ConnectionState.IDLE
        assert status.reason is None
    else:
        assert status.state is ConnectionState.DISCONNECTED
        assert status.reason == failure


def test_open_failure_does_not_affect_other_app(tmp_path):
    failed = FakeSource(opens=False)
    recorder = FakeRecorder()
    app = create_app(Settings(tmp_path), source_factory=lambda camera: failed,
                     recorder_factory=lambda camera: recorder)
    other = create_app(Settings(tmp_path / "other"))
    streams = app.extensions["camera_streams"]
    try:
        with app.test_client() as client:
            assert client.post("/api/cameras", json={"name": "A", "address": "10.0.0.2"}).status_code == 201
            with client.get("/video/A") as response:
                assert response.status_code == 200 and response.data == b""
            assert other.test_client().get("/api/cameras").json == []
            camera = app.extensions["camera_queries"].snapshot()[0]
            assert streams.connection_status(camera.camera_id).reason == "open_failed"
    finally:
        streams.close()
        other.extensions["camera_streams"].close()
    assert failed.closed.is_set()
    assert recorder.closed.is_set()


def test_delete_stops_watcher_and_clears_registration(harness):
    client, streams, queries, sources, recorders, _, _, _ = harness
    worker = streams.open_stream("A")
    source = sources[0][1]
    assert source.reading.wait(2)
    source.inputs.put(FakeFrame())
    frames = worker.watch()
    assert next(frames) == b"jpeg"
    with ThreadPoolExecutor(max_workers=1) as pool:
        deleted = pool.submit(streams.remove, "A")
        assert list(frames) == []
        source.inputs.put(FakeFrame())
        assert deleted.result(timeout=2)
    assert queries.snapshot() == ()
    assert source.closed.is_set() and recorders[0].closed.is_set()
    assert client.get("/video/A").status_code == 404

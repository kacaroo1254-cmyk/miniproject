from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from threading import Event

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

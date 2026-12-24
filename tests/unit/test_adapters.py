from datetime import datetime
from types import SimpleNamespace
import sys

import cv2
import numpy as np
import pytest

from miniproject.domain.models.detection import Detection
from miniproject.infrastructure.camera.opencv_frame_source import OpenCVFrameSource
from miniproject.infrastructure.detection.yolo_detector import YoloDetector
from miniproject.infrastructure.recording.opencv_recorder import OpenCVRecorder
from miniproject.infrastructure.streaming.jpeg_encoder import encode_jpeg
from tests.fakes.media import FakeClock, FakeFrame


def test_structured_detections_and_lazy_shared_yolo(monkeypatch, tmp_path):
    calls = []
    boxes = SimpleNamespace(xyxy=np.array([[1, 2, 3, 4]]), conf=np.array([0.75]), cls=np.array([2]))
    result = SimpleNamespace(boxes=boxes, names={2: "car"})

    def fake_yolo(path):
        calls.append(path)
        return lambda frame, verbose: [result]

    monkeypatch.setitem(sys.modules, "ultralytics", SimpleNamespace(YOLO=fake_yolo))
    adapter = YoloDetector(tmp_path / "yolo26n.pt")
    assert calls == []
    expected = (Detection("car", 0.75, (1, 2, 3, 4), 2),)
    assert adapter.detect(FakeFrame()) == expected
    assert adapter.detect(FakeFrame()) == expected
    assert calls == [str(tmp_path / "yolo26n.pt")]


def test_mp4_record_playback_and_jpeg(tmp_path):
    clock = FakeClock()
    recorder = OpenCVRecorder(tmp_path, "A", 10, clock=clock, wall_clock=lambda: datetime(2026, 12, 24, 12))
    frame = np.full((32, 48, 3), (40, 80, 160), dtype=np.uint8)
    try:
        assert recorder.write(frame) == "A_120000.mp4"
        clock.now = 0.31
        recorder.write(frame)
    finally:
        recorder.close()
    assert recorder.write(frame) == "A_120000_1.mp4"
    recorder.close()
    source = OpenCVFrameSource(str(tmp_path / "A_120000.mp4"), 3000, 5000)
    try:
        assert source.open()
        decoded = source.read()
        assert decoded.shape == frame.shape
        jpeg = encode_jpeg(decoded)
        assert jpeg.startswith(b"\xff\xd8")
        assert jpeg.endswith(b"\xff\xd9")
        count = 1
        while source.read() is not None:
            count += 1
        assert count == 4
    finally:
        source.close()
    assert source.read() is None


@pytest.mark.parametrize("raise_on_open", [False, True])
def test_failed_writer_is_released(monkeypatch, tmp_path, raise_on_open):
    released = []

    class Writer:
        def open(self, *args):
            if raise_on_open:
                raise OSError("test")
            return False

        def release(self):
            released.append(True)

    monkeypatch.setattr(cv2, "VideoWriter", Writer)
    recorder = OpenCVRecorder(tmp_path, "A", 10)
    with pytest.raises(OSError):
        recorder.write(FakeFrame())
    assert released == [True]
    recorder.close()
    assert released == [True]

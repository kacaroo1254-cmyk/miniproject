import codecs
import csv
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import pytest

from miniproject.application.services.camera_registry import CameraRegistry
from miniproject.application.services.logging_service import LoggingService
from miniproject.domain.models.detection import Detection
from miniproject.domain.policies.camera_validation import validate_camera
from miniproject.infrastructure.persistence.csv_log_repository import CsvLogRepository
from tests.fakes.media import FakeClock


@pytest.mark.parametrize(("name", "address"), [
    ("A-1", "10.0.0.1"), ("a" * 21, "10.0.0.1"),
    ("A", "1.1.1.1"), ("A", "10.0.0.1:65536"), ("A", "10.0.0.1:xyz"),
])
def test_invalid_camera(name, address):
    with pytest.raises(ValueError):
        validate_camera(name, address)


def test_camera_identity_and_stream_urls():
    registry = CameraRegistry()
    first = registry.add("카메라1", "http://10.0.0.2/")
    other = registry.add("B", "10.0.0.2")
    assert first.stream_url == "http://10.0.0.2/stream"
    updated = registry.add(first.name, "10.0.0.3:65535/live/")
    assert updated.stream_url == "http://10.0.0.3:65535/live"
    assert registry.by_id(first.camera_id) == updated
    assert registry.by_name("B") == other
    assert registry.remove(first.name) == updated
    assert registry.by_id(first.camera_id) is None
    assert registry.add(first.name, first.address).camera_id != first.camera_id


def test_period_boundaries_and_independent_cameras(tmp_path):
    registry = CameraRegistry()
    a = registry.add("A", "10.0.0.2")
    b = registry.add("B", "10.0.0.2")
    clock = FakeClock()
    path = tmp_path / "logs" / "detections.csv"
    logging = LoggingService(CsvLogRepository(path), 2, clock, lambda: datetime(2026, 12, 24))
    detection = Detection("person", 0.9, (0, 0, 1, 1), 0)
    assert logging.observe(a, (detection, detection), None) == 0
    clock.now = 1.999
    assert logging.observe(a, (detection,), 0) == 0
    assert logging.observe(b, (detection,), None) == 1.999
    clock.now = 2
    assert logging.observe(a, (detection,), 0) == 2
    text = path.read_text(encoding="utf-8-sig")
    assert text.splitlines() == [
        "시각,카메라,종류,개수",
        "2026-12-24 00:00:00,A,person,2",
        "2026-12-24 00:00:00,B,person,1",
        "2026-12-24 00:00:00,A,person,1",
    ]


def test_csv_concurrent_batches_and_existing_header(tmp_path):
    path = tmp_path / "detections.csv"
    timestamp = datetime(2026, 12, 24)
    CsvLogRepository(path).append(timestamp, "Initial", {})
    repository = CsvLogRepository(path)

    def append(camera_number):
        repository.append(timestamp, str(camera_number), {"person": 2, "car": 1})

    with ThreadPoolExecutor(max_workers=8) as pool:
        list(pool.map(append, range(32)))
    assert path.read_bytes().count(codecs.BOM_UTF8) == 1
    with path.open(encoding="utf-8-sig", newline="") as file:
        header, *rows = csv.reader(file)
    assert header == ["시각", "카메라", "종류", "개수"]
    assert len(rows) == 64
    for first, second in zip(rows[::2], rows[1::2], strict=True):
        assert first[1] == second[1]
        assert first[2:] == ["person", "2"]
        assert second[2:] == ["car", "1"]

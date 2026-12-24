from dataclasses import dataclass, field
from queue import Queue
from threading import Event

from miniproject.domain.models.detection import Detection


@dataclass
class FakeClock:
    now: float = 0

    def __call__(self):
        return self.now


@dataclass
class FakeFrame:
    name: str = "raw"
    shape: tuple[int, ...] = (32, 48, 3)

    def copy(self):
        return FakeFrame(self.name, self.shape)


@dataclass
class FakeSource:
    opens: bool = True
    inputs: Queue = field(default_factory=Queue)
    opened: Event = field(default_factory=Event)
    reads: Queue = field(default_factory=Queue)
    reading: Event = field(default_factory=Event)
    closed: Event = field(default_factory=Event)

    def open(self):
        self.opened.set()
        return self.opens

    def read(self):
        self.reading.set()
        self.reads.put(None)
        item = self.inputs.get(timeout=3)
        if isinstance(item, Exception):
            raise item
        return item

    def close(self):
        self.closed.set()


@dataclass
class FakeDetector:
    events: list = field(default_factory=list)
    error: Exception | None = None

    def detect(self, frame):
        self.events.append(("detect", frame.name))
        if self.error is not None:
            raise self.error
        return (Detection("person", 0.9, (0, 0, 10, 10), 0),)


@dataclass
class FakeRecorder:
    events: list = field(default_factory=list)
    closed: Event = field(default_factory=Event)

    def write(self, frame):
        self.events.append(("record", frame.name))
        return "A_120000.mp4"

    def close(self):
        self.closed.set()

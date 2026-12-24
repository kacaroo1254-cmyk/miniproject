from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RecordingInfo:
    camera_id: str
    camera_name: str
    recording: bool = False
    file: str = ""


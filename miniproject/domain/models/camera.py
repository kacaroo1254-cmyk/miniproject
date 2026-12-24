from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Camera:
    camera_id: str
    name: str
    address: str

    @property
    def stream_url(self) -> str:
        suffix = "" if "/" in self.address else "/stream"
        return f"http://{self.address}{suffix}"


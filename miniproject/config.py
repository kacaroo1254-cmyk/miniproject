from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Settings:
    root: Path = Path(__file__).resolve().parents[1]
    open_timeout_ms: int = 3000
    read_timeout_ms: int = 5000
    idle_seconds: float = 5.0
    log_seconds: float = 2.0
    recording_fps: int = 10
    # ====================================================
    # 조건별 이벤트 로그 설정
    # ====================================================

    # 관심 객체의 상태 변화가 확정되기 위해
    # 동일한 상태를 유지해야 하는 시간(초)
    event_stable_seconds: float = 1.0

    # 관심 객체 종류와 허용 최대 개수
    #
    # person: 5명까지 허용
    # car: 3대까지 허용
    #
    # 실제 프로젝트 요구사항에 맞게 변경할 수 있다.
    event_target_classes: tuple[tuple[str, int], ...] = (
        ("person", 5),
        ("car", 3)
    )

    def __post_init__(self) -> None:
        object.__setattr__(self, "root", self.root.resolve())

    @property
    def camera_registry_path(self) -> Path:
        return self.root / "data" / "cameras.json"

    @property
    def model_path(self) -> Path:
        return self.root / "yolo26n.pt"

    @property
    def log_path(self) -> Path:
        return self.root / "logs" / "detections.csv"

    @property
    def recording_directory(self) -> Path:
        return self.root / "recordings"

    @property
    def snapshot_directory(self) -> Path:
        return self.root / "logs" / "snapshots"

    @property
    def photo_csv_path(self) -> Path:
        return self.root / "logs" / "detection_photos.csv"

    @property
    def event_log_directory(self) -> Path:
        """
        조건별 이벤트 로그 저장 디렉터리를 반환한다.

        프로젝트 루트를 기준으로 logs/events 경로를 사용하여
        애플리케이션의 실행 위치가 변경되어도
        동일한 위치에 이벤트 로그를 저장할 수 있도록 한다.

        Returns:
            Path:
                이벤트 로그 저장 디렉터리 경로.
        """

        return self.root / "logs" / "events"
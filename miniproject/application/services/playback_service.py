import re
from datetime import datetime
from pathlib import Path


class PlaybackService:
    """Manage saved recording files for playback."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory.resolve()

    def list_recordings(self) -> list[dict]:
        """Return saved MP4 recording information."""
        if not self._directory.is_dir():
            return []

        recordings = []

        for path in self._directory.glob("*.mp4"):
            if not path.is_file():
                continue

            stat = path.stat()

            # Extract camera name from the filename
            match = re.fullmatch(
                r"(.+)_\d{6}(?:_\d+)?",
                path.stem
            )

            camera_name = match.group(1) if match else "알 수 없음"

            recordings.append({
                "file": path.name,
                "camera_name": camera_name,
                "recorded_at": datetime.fromtimestamp(
                    stat.st_mtime
                ).isoformat(timespec="seconds"),
                "size_bytes": stat.st_size,
            })

        return sorted(
            recordings,
            key=lambda item: item["recorded_at"],
            reverse=True
        )

    def get_recording(self, file_name: str) -> Path | None:
        """Return a safe path to an existing MP4 file."""
        if not file_name or Path(file_name).name != file_name:
            return None

        if Path(file_name).suffix.lower() != ".mp4":
            return None

        path = (self._directory / file_name).resolve()

        if path.parent != self._directory:
            return None

        if not path.is_file():
            return None

        return path


from pathlib import Path
from datetime import datetime


class PlaybackService:
    """녹화 폴더에서 MP4 목록과 재생 경로를 관리한다."""

    def __init__(self, directory: Path) -> None:
        self._directory = directory.resolve()

    def list_recordings(self) -> list[dict[str, str]]:
        """녹화 폴더의 MP4 파일 목록을 조회한다."""

        if not self._directory.is_dir():
            return []

        recordings = []

        for path in self._directory.iterdir():
            if not path.is_file() or path.suffix.lower() != ".mp4":
                continue

            modified_at = datetime.fromtimestamp(
                path.stat().st_mtime
            )

            recordings.append({
                "recording_id": path.name,
                "camera_name": path.stem,
                "started_at": modified_at.strftime("%Y-%m-%d %H:%M:%S"),
            })

        return sorted(
            recordings,
            key=lambda item: item["started_at"],
            reverse=True,
        )

    def get_recording(self, file_name: str) -> Path | None:
        """파일명을 확인하고 안전한 영상 경로를 반환한다."""

        if not file_name or Path(file_name).name != file_name:
            return None

        if Path(file_name).suffix.lower() != ".mp4":
            return None

        path = (self._directory / file_name).resolve()

        if path.parent != self._directory or not path.is_file():
            return None

        return path

    def delete_recording(self, file_name: str) -> None:
        if self.get_recording(file_name) is None:
            raise FileNotFoundError(file_name)
        (self._directory / file_name).unlink()

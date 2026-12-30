from pathlib import Path
from logging import getLogger

from miniproject.application.ports.recorder import Recorder
from miniproject.domain.models.frame import Frame
from miniproject.infrastructure.recording.video_converter import (
    VideoConverter,
)


class ConvertingRecorder:
    """녹화 종료 후 영상을 H.264로 변환한다."""

    def __init__(
        self,
        recorder: Recorder,
        converter: VideoConverter,
        directory: Path,
    ) -> None:
        self._recorder = recorder
        self._converter = converter
        self._directory = directory
        self._file_name = ""

    def write(self, frame: Frame) -> str:
        # 기존 녹화 기능 사용
        self._file_name = self._recorder.write(frame)
        return self._file_name

    def close(self) -> None:
        self._recorder.close()

        # 녹화 파일이 없으면 변환하지 않는다.
        if not self._file_name:
            return

        source = self._directory / self._file_name
        self._file_name = ""

        # 변환 중에는 MP4 목록에 노출되지 않도록 한다.
        temp_directory = self._directory / ".converting"
        temp_directory.mkdir(parents=True, exist_ok=True)

        output = temp_directory / source.name

        try:
            self._converter.convert(source, output)

            # 변환 성공 후 기존 영상 교체
            output.replace(source)

        except Exception as error:
            getLogger(__name__).error(
                "영상 변환 실패: %s", error
            )

        finally:
            output.unlink(missing_ok=True)
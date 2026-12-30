import subprocess
from pathlib import Path

import imageio_ffmpeg


class VideoConverter:
    """녹화 영상을 브라우저에서 재생 가능한 H.264로 변환한다."""

    def convert(self, source: Path, output: Path) -> Path:
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()

        # 브라우저 호환 코덱으로 영상 변환
        subprocess.run(
            [
                ffmpeg,
                "-y",
                "-i", str(source),
                "-c:v", "libx264",
                "-pix_fmt", "yuv420p",
                "-movflags", "+faststart",
                "-an",
                str(output),
            ],
            check=True,
        )

        return output
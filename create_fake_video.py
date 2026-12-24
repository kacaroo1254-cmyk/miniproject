
import cv2
import numpy as np
from pathlib import Path

output_dir = Path("miniproject/recordings")
output_dir.mkdir(parents=True, exist_ok=True)

output_path = output_dir / "버스카메라_120000.mp4"

width, height = 640, 360
fps = 20
duration = 5

fourcc = cv2.VideoWriter_fourcc(*"mp4v")
writer = cv2.VideoWriter(
    str(output_path), fourcc, fps, (width, height)
)

if not writer.isOpened():
    raise RuntimeError("MP4 영상 생성에 실패했습니다.")

for frame_no in range(fps * duration):
    frame = np.full((height, width, 3), (235, 240, 245), dtype=np.uint8)

    x = 20 + frame_no * 5

    cv2.rectangle(frame, (x, 180), (x + 180, 270), (40, 130, 220), -1)
    cv2.rectangle(frame, (x + 20, 195), (x + 130, 235), (220, 230, 240), -1)
    cv2.circle(frame, (x + 40, 275), 15, (30, 30, 30), -1)
    cv2.circle(frame, (x + 145, 275), 15, (30, 30, 30), -1)

    cv2.putText(
        frame, "FAKE BUS VIDEO",
        (20, 40), cv2.FONT_HERSHEY_SIMPLEX,
        1, (20, 20, 20), 2
    )

    writer.write(frame)

writer.release()

print(f"영상 생성 완료: {output_path}")

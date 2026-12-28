"""
탐지 사진 저장 및 검색 기능 전용 실행 파일.

기존 Flask 프로젝트를 재사용하고,
사진 저장 기능과 검색 API를 추가로 활성화한다.

기존 app.py 및 app_factory.py는 수정하지 않는다.
"""

import os

from pathlib import Path
from miniproject.app_factory import create_app

from miniproject.infrastructure.persistence.photo_repository import (
    PhotoRepository
)

from miniproject.application.services.photo_search_service import (
    PhotoSearchService
)

from miniproject.web.routes.detection_photos import (
    create_detection_photos
)


# ====================================================
# 1. 프로젝트 및 사진 저장 경로 설정
# ====================================================

ROOT = Path(__file__).resolve().parent

SNAPSHOT_DIR = ROOT / "logs" / "snapshots"
PHOTO_CSV = ROOT / "logs" / "detection_photos.csv"


# ====================================================
# 2. 탐지 사진 저장 기능 활성화
# ====================================================

# FramePipeline이 사용하는 환경 변수 설정
os.environ["MINIPROJECT_CAPTURE_DIR"] = str(SNAPSHOT_DIR)


# ====================================================
# 3. 기존 Flask 애플리케이션 생성
# ====================================================

app = create_app()


# ====================================================
# 4. 사진 저장소 및 검색 서비스 생성
# ====================================================

photo_repository = PhotoRepository(PHOTO_CSV)

photo_search_service = PhotoSearchService(
    repository=photo_repository,
    snapshot_directory=SNAPSHOT_DIR
)


# ====================================================
# 5. 사진 검색 전용 Blueprint 등록
# ====================================================

app.register_blueprint(
    create_detection_photos(
        search_service=photo_search_service,
        snapshot_directory=SNAPSHOT_DIR
    )
)


# ====================================================
# 6. Flask 서버 실행
# ====================================================

if __name__ == "__main__":

    try:
        app.run(host="127.0.0.1", port=5050)

    finally:
        # 서버 종료 시 카메라 스트리밍 자원 정리
        app.extensions["camera_streams"].close()
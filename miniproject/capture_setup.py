"""
탐지 사진 기능 조립 모듈.

담당 기능:
    1. 탐지 사진 정보 저장소를 생성한다.
    2. 탐지 사진 검색 서비스를 생성한다.
    3. 탐지 사진 검색 Blueprint를 Flask 앱에 등록한다.

목적:
    탐지 사진 기능의 조립 과정을 별도 모듈로 분리하여
    기존 app_factory.py의 수정 범위를 최소화한다.
"""

from pathlib import Path
from flask import Flask

# 탐지 사진 정보 저장소
from miniproject.infrastructure.persistence.photo_repository import (
    PhotoRepository
)

# 탐지 사진 검색 서비스
from miniproject.application.services.photo_search_service import (
    PhotoSearchService
)

# 탐지 사진 검색 Blueprint
from miniproject.web.routes.detection_photos import (
    create_detection_photos
)


def register_capture_features(
    app: Flask,
    snapshot_directory: Path,
    photo_csv: Path
) -> None:
    """
    Flask 앱에 탐지 사진 검색 기능을 등록한다.

    Args:
        app: 기능을 등록할 Flask 애플리케이션
        snapshot_directory: JPEG 사진 저장 폴더
        photo_csv: 탐지 사진 정보 CSV 파일 경로
    """

    # 1. 탐지 사진 정보를 조회할 CSV 저장소 생성
    repository = PhotoRepository(photo_csv)

    # 2. 저장소와 사진 경로를 검색 서비스에 전달
    search_service = PhotoSearchService(
        repository=repository,
        snapshot_directory=snapshot_directory
    )

    # 3. 탐지 사진 검색 Blueprint 생성
    routes = create_detection_photos(
        search_service=search_service,
        snapshot_directory=snapshot_directory
    )

    # 4. Flask 애플리케이션에 Blueprint 등록
    app.register_blueprint(routes)
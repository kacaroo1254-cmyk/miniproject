from pathlib import Path

from flask import Flask

from miniproject.application.services.photo_search_service import (
    PhotoSearchService
)
from miniproject.infrastructure.persistence.photo_repository import (
    PhotoRepository
)
from miniproject.web.routes.detection_photos import (
    create_detection_photos
)


def register_capture_features(
    app: Flask,
    snapshot_directory: Path,
    photo_csv: Path
) -> None:
    """탐지 사진 검색 기능을 Flask 앱에 등록한다."""
    photo_repository = PhotoRepository(photo_csv)
    photo_search_service = PhotoSearchService(
        repository=photo_repository,
        snapshot_directory=snapshot_directory
    )
    app.register_blueprint(
        create_detection_photos(
            search_service=photo_search_service,
            snapshot_directory=snapshot_directory
        )
    )

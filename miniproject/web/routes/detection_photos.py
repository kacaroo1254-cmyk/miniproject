"""
탐지 사진 검색 API 모듈.

담당 기능:
    1. 사용자로부터 사진 검색 조건을 전달받는다.
    2. 조건별 탐지 사진 검색 결과를 JSON으로 반환한다.
    3. 카메라 이름 및 탐지 객체 종류 목록을 반환한다.
    4. 저장된 JPEG 사진을 브라우저에 반환한다.

기존 카메라 및 녹화 API와 별도의 Blueprint로 관리한다.
"""

from pathlib import Path

from flask import (
    Blueprint,
    jsonify,
    request,
    send_from_directory,
    abort,
    render_template
)

from miniproject.application.services.photo_search_service import (
    PhotoSearchService
)


def create_detection_photos(
    search_service: PhotoSearchService,
    snapshot_directory: Path
) -> Blueprint:
    """
    탐지 사진 관련 API를 관리하는 Blueprint를 생성한다.

    Args:
        search_service: 사진 검색 서비스
        snapshot_directory: JPEG 사진 저장 폴더

    Returns:
        Blueprint: 탐지 사진 검색 전용 Blueprint
    """

    # 사진 검색 관련 API를 하나의 모듈로 관리한다.
    photos = Blueprint("detection_photos", __name__)

    # ====================================================
    # 0. 탐지 사진 검색 페이지
    # ====================================================

    @photos.get("/captures")
    def detection_photos_page():
        """탐지 사진 검색 HTML 화면을 반환한다."""

        return render_template("detection_photos.html")
    # ====================================================
    # 1. 조건별 사진 검색 API
    # ====================================================

    @photos.get("/api/captures/search")
    def search_photos():
        """사용자의 검색 조건에 해당하는 사진을 반환한다."""

        # GET 방식으로 전달된 검색 조건 확인
        # 입력값이 없는 경우 빈 문자열을 사용한다.
        # 카메라 고유 식별자를 검색 조건으로 전달받는다.
        camera_id = request.args.get("camera_id", "").strip()
        label = request.args.get("label", "").strip()
        date = request.args.get("date", "").strip()
        time_from = request.args.get("time_from", "").strip()
        time_to = request.args.get("time_to", "").strip()

        try:
            # 검색 조건을 서비스에 전달한다.
            results = search_service.search(
                camera_id=camera_id,
                label=label,
                date=date,
                time_from=time_from,
                time_to=time_to
            )

        except ValueError as error:
            # 잘못된 날짜 및 시간 조건에 대한 오류 응답
            return jsonify(error=str(error)), 400

        # 검색 결과 개수와 사진 정보를 JSON으로 반환한다.
        return jsonify({
            "count": len(results),
            "photos": results
        }), 200

    # ====================================================
    # 2. 검색 옵션 조회 API
    # ====================================================

    @photos.get("/api/captures/options")
    def search_options():
        """
        사진 검색에 사용할 카메라 이름 및
        탐지 객체 종류 목록을 반환한다.
        """

        options = search_service.get_options()

        return jsonify(options), 200

    # ====================================================
    # 3. JPEG 사진 조회 API
    # ====================================================

    @photos.get("/api/captures/images/<filename>")
    def get_photo(filename):
        """저장된 JPEG 이미지 파일을 브라우저에 반환한다."""

        # JPEG 사진만 조회할 수 있도록 제한한다.
        if (
            "/" in filename
            or "\\" in filename
            or not filename.lower().endswith(".jpg")
        ):
            abort(404)

        # 실제 사진 경로 생성
        photo_path = (
            snapshot_directory / filename
        ).resolve()

        # 사진 저장 폴더 외부의 파일 접근 방지
        if photo_path.parent != snapshot_directory.resolve():
            abort(404)

        # 사진이 존재하지 않는 경우 404 오류 반환
        if not photo_path.is_file():
            abort(404)

        # 지정된 폴더에서 JPEG 사진을 반환한다.
        return send_from_directory(
            snapshot_directory.resolve(),
            filename
        )

    # 모든 사진 관련 API가 정의된 Blueprint 반환
    return photos
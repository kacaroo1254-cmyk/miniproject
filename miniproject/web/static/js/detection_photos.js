
/* ====================================================
   탐지 사진 검색 화면 전용 JavaScript

   담당 기능:
   1. 카메라 및 탐지 객체 목록 조회
   2. 카메라 ID 기반 조건별 사진 검색
   3. 탐지 사진 카드 동적 생성
   4. 검색 조건 및 결과 초기화
   5. 사진 확대 및 상세 정보 표시
   6. 중복 카메라 이름 구분
   7. 비동기 검색 요청 관리
   8. 이미지 및 API 오류 처리

   기존 팀원 JavaScript와 독립적으로 관리한다.
   ==================================================== */


/* ====================================================
   1. HTML 요소 및 API 주소 가져오기
   ==================================================== */

// 탐지 사진 검색 화면의 최상위 요소
const app = document.getElementById("capture-app");

// HTML의 data 속성에 저장된 API 주소
const searchUrl = app.dataset.search;
const optionsUrl = app.dataset.options;
const imageUrl = app.dataset.image;

// 검색 조건 입력 요소
const searchForm = document.getElementById("capture-search-form");
const cameraSelect = document.getElementById("camera-id");
const labelSelect = document.getElementById("label");

// 검색 버튼 및 상태 메시지
const searchButton = document.getElementById("capture-search");
const message = document.getElementById("message");

// 검색 결과 표시 요소
const captureGrid = document.getElementById("capture-grid");
const captureCount = document.getElementById("capture-count");
const captureEmpty = document.getElementById("capture-empty");

// 사진 상세 보기 팝업 요소
const captureDialog = document.getElementById("capture-dialog");
const dialogClose = document.getElementById("capture-dialog-close");
const capturePreview = document.getElementById("capture-preview");
const captureDetail = document.getElementById("capture-detail");


/* ====================================================
   2. 비동기 검색 요청 관리 변수
   ==================================================== */

// 현재 진행 중인 검색 요청을 관리한다.
let activeController = null;

// 각 검색 요청을 구분하기 위한 식별값
let requestSequence = 0;


/* ====================================================
   3. 공통 API 요청 함수
   ==================================================== */

// 서버에 GET 요청을 보내고 JSON 응답을 반환한다.
// signal을 전달하면 진행 중인 요청을 취소할 수 있다.
async function requestJson(url, signal = undefined) {

    const response = await fetch(url, {
        signal: signal,
        cache: "no-store"
    });

    // 서버 응답 형식 확인
    const contentType =
        response.headers.get("content-type") || "";

    // JSON이 아닌 오류 응답에 대한 예외 처리
    if (!contentType.includes("application/json")) {

        throw new Error(
            `서버 응답 오류 (${response.status})`
        );
    }

    // JSON 데이터를 JavaScript 객체로 변환한다.
    const data = await response.json();

    // HTTP 요청 실패 여부 확인
    if (!response.ok) {

        throw new Error(
            data.error || `요청 실패 (${response.status})`
        );
    }

    return data;
}


/* ====================================================
   4. 검색 상태 메시지 표시
   ==================================================== */

function showMessage(text = "", type = "") {

    // 이전 상태에 적용된 CSS 클래스 제거
    message.classList.remove("is-error", "is-success");

    message.textContent = text;

    if (type === "error") {
        message.classList.add("is-error");
    }

    if (type === "success") {
        message.classList.add("is-success");
    }
}


/* ====================================================
   5. 검색 옵션 생성
   ==================================================== */

function addOption(select, value, text) {

    const option = document.createElement("option");

    // 서버에 전달할 실제 검색값
    option.value = value;

    // 사용자에게 표시할 이름
    option.textContent = text;

    select.appendChild(option);
}


/* ====================================================
   6. 카메라 및 탐지 객체 목록 조회
   ==================================================== */

async function loadOptions() {

    try {

        const data = await requestJson(optionsUrl);

        // 응답 데이터 구조 확인
        if (
            !Array.isArray(data.cameras) ||
            !Array.isArray(data.labels)
        ) {
            throw new Error("검색 옵션 데이터 형식이 올바르지 않습니다.");
        }

        cameraSelect.replaceChildren();
        labelSelect.replaceChildren();

        addOption(cameraSelect, "", "전체 카메라");
        addOption(labelSelect, "", "전체 객체");

        // 동일한 카메라 이름의 개수를 확인한다.
        const nameCounts = new Map();

        for (const camera of data.cameras) {

            const count = nameCounts.get(camera.name) || 0;

            nameCounts.set(camera.name, count + 1);
        }

        // 카메라 선택 옵션 생성
        for (const camera of data.cameras) {

            let displayName = camera.name;

            // 동일한 이름이 존재하면 고유 ID도 함께 표시한다.
            if (nameCounts.get(camera.name) > 1) {

                displayName =
                    `${camera.name} (${camera.camera_id})`;
            }

            // 검색값은 항상 카메라 고유 ID를 사용한다.
            addOption(
                cameraSelect,
                camera.camera_id,
                displayName
            );
        }

        // 탐지 객체 선택 옵션 생성
        for (const label of data.labels) {

            addOption(labelSelect, label, label);
        }

    } catch (error) {

        showMessage(
            `검색 옵션 조회 실패: ${error.message}`,
            "error"
        );
    }
}


/* ====================================================
   7. 사용자 검색 조건 수집
   ==================================================== */

function getSearchParams() {

    // form 내부의 검색 조건을 한 번에 가져온다.
    const formData = new FormData(searchForm);

    const params = new URLSearchParams();

    for (const [key, value] of formData.entries()) {

        // 빈 검색 조건은 서버에 전달하지 않는다.
        if (value.trim() !== "") {

            params.set(key, value.trim());
        }
    }

    return params;
}


/* ====================================================
   8. 검색 시간 조건 검증
   ==================================================== */

function validateSearchParams(params) {

    const timeFrom = params.get("time_from");
    const timeTo = params.get("time_to");

    // 시작 시간이 종료 시간보다 늦은 경우
    if (timeFrom && timeTo && timeFrom > timeTo) {

        throw new Error(
            "시작 시간은 종료 시간보다 늦을 수 없습니다."
        );
    }
}


/* ====================================================
   9. 탐지 사진 조회 주소 생성
   ==================================================== */

function getImageUrl(filename) {

    return imageUrl.replace(
        "FILENAME.jpg",
        encodeURIComponent(filename)
    );
}


/* ====================================================
   10. 이미지 로딩 실패 처리
   ==================================================== */

function handleImageError(image) {

    // 이미지 로딩 실패 상태를 표시한다.
    image.classList.add("is-image-error");

    // 이미지가 표시되지 않을 때 안내할 대체 문구
    image.alt = "탐지 사진을 불러올 수 없습니다.";
}


/* ====================================================
   11. 탐지 객체 정보 요소 생성
   ==================================================== */

function createObjectList(detectionInfo) {

    const objects = document.createElement("div");

    objects.className = "capture-objects";

    // 객체 이름과 탐지 개수를 가져온다.
    for (const [label, count] of Object.entries(
        detectionInfo || {}
    )) {

        const object = document.createElement("span");

        object.className = "capture-object";
        object.textContent = `${label} : ${count}개`;

        objects.appendChild(object);
    }

    // 탐지 객체 정보가 없는 경우
    if (objects.childElementCount === 0) {

        objects.textContent = "탐지 객체 정보 없음";
    }

    return objects;
}


/* ====================================================
   12. 사진 상세 정보 요소 생성
   ==================================================== */

function createDetailRow(label, value) {

    const row = document.createElement("p");
    const title = document.createElement("strong");
    const content = document.createElement("span");

    title.textContent = `${label}: `;
    content.textContent = value;

    row.append(title, content);

    return row;
}


/* ====================================================
   13. 사진 확대 및 상세 보기
   ==================================================== */

function openPhotoDetail(photo) {

    // 이전 상세 정보를 제거한다.
    captureDetail.replaceChildren();

    // 이전 이미지 오류 상태 제거
    capturePreview.classList.remove("is-image-error");

    // 선택한 사진을 확대 영역에 표시한다.
    capturePreview.alt = `${photo.name} 탐지 사진`;
    capturePreview.src = getImageUrl(photo["사진"]);

    // 카메라 및 탐지 정보 생성
    captureDetail.append(

        createDetailRow(
            "카메라 이름",
            photo.name
        ),

        createDetailRow(
            "카메라 ID",
            photo.camera_id
        ),

        createDetailRow(
            "탐지 시각",
            photo["시각"]
        ),

        createDetailRow(
            "사진 파일명",
            photo["사진"]
        ),

        createDetailRow(
            "탐지 객체",
            ""
        ),

        createObjectList(
            photo["탐지정보"]
        )
    );

    // 상세 보기 팝업 열기
    if (!captureDialog.open) {

        captureDialog.showModal();
    }
}


/* ====================================================
   14. 사진 상세 보기 닫기
   ==================================================== */

function closePhotoDetail() {

    if (captureDialog.open) {

        captureDialog.close();
    }
}

// 팝업이 닫힌 이후 이전 이미지 및 상세 정보 제거
function clearPhotoDetail() {

    capturePreview.removeAttribute("src");
    capturePreview.classList.remove("is-image-error");

    captureDetail.replaceChildren();
}


/* ====================================================
   15. 탐지 사진 카드 생성
   ==================================================== */

function createPhotoCard(photo) {

    // 개별 탐지 사진 카드
    const card = document.createElement("article");

    card.className = "capture-card";

    // 탐지 사진 이미지
    const image = document.createElement("img");

    image.className = "capture-image";
    image.alt = `${photo.name} 탐지 사진`;
    image.loading = "lazy";

    // 이미지 로딩 실패 시 예외 처리
    image.addEventListener("error", () => {

        handleImageError(image);
    });

    image.src = getImageUrl(photo["사진"]);

    // 사진 정보 영역
    const body = document.createElement("div");

    body.className = "capture-card-body";

    // 카메라 이름
    const cameraName = document.createElement("h3");

    cameraName.className = "capture-camera-name";
    cameraName.textContent = photo.name;

    // 카메라 ID는 마우스를 올렸을 때도 확인할 수 있다.
    cameraName.title = `카메라 ID: ${photo.camera_id}`;

    // 사진 탐지 시각
    const time = document.createElement("p");

    time.className = "capture-time";
    time.textContent = photo["시각"];

    // 탐지 객체 정보
    const objects = createObjectList(
        photo["탐지정보"]
    );

    // 상세 보기 버튼
    const detailButton = document.createElement("button");

    detailButton.type = "button";
    detailButton.className = "capture-detail-button";
    detailButton.textContent = "상세 보기";

    // 상세 보기 버튼 클릭 시 팝업 실행
    detailButton.addEventListener("click", () => {

        openPhotoDetail(photo);
    });

    // 사진 정보 영역에 요소 추가
    body.append(
        cameraName,
        time,
        objects,
        detailButton
    );

    // 사진 카드 구성
    card.append(image, body);

    return card;
}


/* ====================================================
   16. 검색 결과 화면 출력
   ==================================================== */

function renderPhotos(photos) {

    // 이전 검색 결과 제거
    captureGrid.replaceChildren();

    // 검색 결과 개수 표시
    captureCount.textContent =
        `검색 결과 ${photos.length}건`;

    // 검색 결과가 없는 경우
    if (photos.length === 0) {

        captureEmpty.hidden = false;

        captureEmpty.textContent =
            "검색 조건에 해당하는 탐지 사진이 없습니다.";

        return;
    }

    // 검색 결과가 있는 경우 안내 문구 숨김
    captureEmpty.hidden = true;

    const fragment = document.createDocumentFragment();

    // 검색 결과마다 사진 카드 생성
    for (const photo of photos) {

        fragment.appendChild(
            createPhotoCard(photo)
        );
    }

    captureGrid.appendChild(fragment);
}


/* ====================================================
   17. 검색 결과 및 안내 문구 초기화
   ==================================================== */

function clearResults(text) {

    captureGrid.replaceChildren();

    captureCount.textContent = "검색 결과 0건";

    captureEmpty.hidden = false;
    captureEmpty.textContent = text;
}


/* ====================================================
   18. 진행 중인 검색 요청 취소
   ==================================================== */

function cancelSearch() {

    // 이전 검색 요청의 식별값을 무효화한다.
    requestSequence += 1;

    // 진행 중인 요청이 존재하는 경우 취소한다.
    if (activeController !== null) {

        activeController.abort();
        activeController = null;
    }

    searchButton.disabled = false;

    captureGrid.setAttribute("aria-busy", "false");
}


/* ====================================================
   19. 탐지 사진 검색 요청
   ==================================================== */

async function searchPhotos(event) {

    // form의 기본 페이지 이동 방지
    event.preventDefault();

    // 중복 검색 요청 방지
    if (searchButton.disabled) {

        return;
    }

    // 검색 조건 수집
    const params = getSearchParams();

    try {

        // 시작 및 종료 시간 검증
        validateSearchParams(params);

    } catch (error) {

        clearResults("검색 조건을 다시 확인해 주세요.");

        showMessage(error.message, "error");

        return;
    }

    // 현재 검색 요청을 구분하기 위한 고유 번호
    const currentRequest = ++requestSequence;

    // 현재 검색 요청을 취소할 수 있는 객체 생성
    const controller = new AbortController();

    activeController = controller;

    searchButton.disabled = true;

    captureGrid.setAttribute("aria-busy", "true");

    showMessage("탐지 사진을 검색하고 있습니다.");

    try {

        const query = params.toString();

        const url = query
            ? `${searchUrl}?${query}`
            : searchUrl;

        // 검색 API 요청
        const data = await requestJson(
            url,
            controller.signal
        );

        // 초기화되거나 무효화된 이전 응답은 사용하지 않는다.
        if (currentRequest !== requestSequence) {

            return;
        }

        // 검색 결과 데이터 구조 확인
        if (!Array.isArray(data.photos)) {

            throw new Error(
                "검색 결과 데이터 형식이 올바르지 않습니다."
            );
        }

        // 검색 결과 출력
        renderPhotos(data.photos);

        showMessage(
            "사진 검색이 완료되었습니다.",
            "success"
        );

    } catch (error) {

        // 취소된 요청은 오류 메시지를 표시하지 않는다.
        if (
            error.name === "AbortError" ||
            currentRequest !== requestSequence
        ) {

            return;
        }

        clearResults(
            "검색 결과를 불러오지 못했습니다."
        );

        showMessage(
            `사진 검색 실패: ${error.message}`,
            "error"
        );

    } finally {

        // 현재 유효한 요청만 검색 상태를 변경할 수 있다.
        if (currentRequest === requestSequence) {

            activeController = null;

            searchButton.disabled = false;

            captureGrid.setAttribute(
                "aria-busy",
                "false"
            );
        }
    }
}


/* ====================================================
   20. 검색 조건 및 결과 초기화
   ==================================================== */

function resetSearch() {

    // 진행 중인 검색 요청 취소
    cancelSearch();

    // 검색 결과 제거
    clearResults(
        "검색 조건을 선택하고 사진 검색 버튼을 눌러 주세요."
    );

    // 상세 보기 팝업 닫기
    closePhotoDetail();

    // 이전 상태 메시지 제거
    showMessage();

    // form의 기본 reset 동작으로 입력 조건도 초기화된다.
}


/* ====================================================
   21. 이벤트 등록
   ==================================================== */

// 사진 검색 버튼 클릭
searchForm.addEventListener(
    "submit",
    searchPhotos
);

// 초기화 버튼 클릭
searchForm.addEventListener(
    "reset",
    resetSearch
);

// 상세 보기 닫기 버튼 클릭
dialogClose.addEventListener(
    "click",
    closePhotoDetail
);

// ESC 또는 닫기 버튼으로 팝업이 닫힌 경우
captureDialog.addEventListener(
    "close",
    clearPhotoDetail
);

// 확대 이미지 로딩 실패 처리
capturePreview.addEventListener("error", () => {

    handleImageError(capturePreview);
});


/* ====================================================
   22. 페이지 초기 실행
   ==================================================== */

// 페이지 접속 시 검색 옵션을 불러온다.
loadOptions();

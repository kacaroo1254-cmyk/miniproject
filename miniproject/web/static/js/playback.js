
// 녹화 영상 목록과 영상 재생 요소
const recordingList = document.getElementById("recording-list");
const videoPlayer = document.getElementById("video-player");
const selectedRecording = document.getElementById("selected-recording");

// Flask API에서 녹화 영상 목록 조회
async function loadRecordings() {
    try {
        const response = await fetch("/api/playback/recordings");

        if (!response.ok) {
            throw new Error("영상 목록을 불러오지 못했습니다.");
        }

        const recordings = await response.json();

        recordingList.innerHTML = "";

        // 녹화된 영상이 없는 경우 안내 메시지 표시
        if (recordings.length === 0) {
            recordingList.textContent = "녹화된 영상이 없습니다.";
            return;
        }

        // 녹화 영상 목록을 버튼으로 생성
        recordings.forEach(recording => {
            const row = document.createElement("div");
            row.className = "recording-row";
            const button = document.createElement("button");
            const url = `/api/playback/recordings/${encodeURIComponent(recording.recording_id)}`;

            button.textContent =
                `${recording.camera_name} - ${recording.started_at}`;

            // 버튼 클릭 시 해당 녹화 영상 재생
            button.addEventListener("click", () => {
                selectedRecording.textContent =
                    `현재 선택한 영상: ${recording.camera_name} (${recording.started_at})`;

                videoPlayer.src = url;

                videoPlayer.load();
                videoPlayer.play().catch(error => {
                    console.error("영상 재생 실패:", error);
             });
            });

            const deleteButton = document.createElement("button");
            deleteButton.className = "delete-recording";
            deleteButton.textContent = "삭제";
            deleteButton.setAttribute("aria-label", `${recording.recording_id} 삭제`);
            deleteButton.addEventListener("click", async () => {
                if (!window.confirm(`‘${recording.recording_id}’ 파일을 삭제할까요?`)) {
                    return;
                }

                if (videoPlayer.getAttribute("src") === url) {
                    videoPlayer.pause();
                    videoPlayer.removeAttribute("src");
                    videoPlayer.load();
                    selectedRecording.textContent = "재생할 영상을 선택해주세요.";
                }

                deleteButton.disabled = true;
                button.disabled = true;
                try {
                    const response = await fetch(url, { method: "DELETE" });
                    if (!response.ok) {
                        const result = await response.json().catch(() => ({}));
                        throw new Error(result.error || "영상 파일을 삭제하지 못했습니다.");
                    }
                    row.remove();
                    if (!recordingList.childElementCount) {
                        recordingList.textContent = "녹화된 영상이 없습니다.";
                    }
                } catch (error) {
                    window.alert(error.message);
                } finally {
                    deleteButton.disabled = false;
                    button.disabled = false;
                }
            });

            row.append(button, deleteButton);
            recordingList.appendChild(row);
        });

    } catch (error) {
        recordingList.textContent = error.message;
    }
}

// 페이지 진입 시 녹화 영상 목록 자동 조회
loadRecordings().catch(error => {
    console.error("영상 목록 조회 실패:", error);
});

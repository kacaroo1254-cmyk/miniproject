    /**
     * 등록된 카메라의 연결 상태를 서버에서 한 번 조회합니다.
     *
     * @returns {Promise<Object>} 카메라 ID별 이름, 상태, 변경 시각, 원인
     * @throws {Error} 서버가 실패 상태 코드를 반환하면 발생합니다.
     */
export async function fetchCamerasStatuses() {

    const response = await fetch("/api/monitoring/cameras");

    if (!response.ok) {
        throw new Error(`카메라 상태를 불러오지 못했습니다.(HTTP ${response.status})`);
    }

    return response.json();
}

    /**
     * 카메라 한 대의 상태를 화면에 표시할 문구로 바꿉니다.
     *
     * @param {Object} status API에서 받은 카메라 한 대의 상태
     * @returns {{notice: string, changedAt: string, reason: string}} 중앙 안내, 변경 시각, 원인
     */
export function getMonitoringMessage(status) {

    if (status.state === "idle")
        return {
            notice: "영상 대기중",
            changedAt: "",
            reason: "",
        };


if (status.state !== "disconnected") {
    return {
        notice: "",
        changedAt: "",
        reason: "",
    };
}

let notice = "카메라 영상을 표시할수 없습니다.";
let reason = "실패 원인을 확인할수 없습니다.";

if (status.reason === "open_failed") {
    notice = "카메라 영상을 열 수 없습니다.";
    reason = "영상 스트림을 열지 못했습니다.";
} else if (status.reason === "read_failed"){
    notice = "카메라 영상수신이 중단됐습니다.";
    reason = "영상 프레임을 읽지 못했습니다.";
}

    return {
        notice,
        changedAt: status.changed_at ?? "",
        reason,
    };
}

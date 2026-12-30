export const cameraStatusEvents = new EventTarget();

const noticesByState = new Map([
    ["registered", "카메라 등록됨"],
    ["connecting", "카메라 연결 중"],
    ["connected", "카메라 연결됨"],
    ["idle", "영상 대기 중"],
    ["stopped", "카메라 연결 중지됨"],
]);

    /**
     * 모니터링 API를 한 번 호출해 등록된 카메라의 최신 연결 상태를 조회합니다.
     *
     * @returns {Promise<Object>} 카메라 ID를 키로, 이름·상태·변경 시각·원인을 값으로 갖는 응답
     * @throws {Error} 요청이 실패하거나 서버가 성공 범위 밖의 HTTP 상태를 반환하면 발생합니다.
     */
export async function fetchCamerasStatuses() {
    const response = await fetch("/api/monitoring/cameras");

    if (!response.ok) {
        throw new Error(`카메라 상태를 불러오지 못했습니다.(HTTP ${response.status})`);
    }

    const statuses = await response.json();
    cameraStatusEvents.dispatchEvent(new CustomEvent("updated", { detail: statuses }));
    return statuses;
}

    /**
     * 카메라 한 대의 상태를 영상 카드의 안내와 상세 정보로 바꿉니다.
     *
     * @param {Object} status API에서 받은 카메라 한 대의 상태
     * @returns {{notice: string, changedAt: string, reason: string}} 영상 카드 안내, 변경 시각, 원인
     */
export function getMonitoringMessage(status) {

        if (status.state !== "disconnected") {
            return {
                notice: noticesByState.get(status.state) ?? "카메라 상태를 확인할 수 없습니다.",
                changedAt: "",
                reason: "",
            };
        }

        let notice = "카메라 영상을 표시할수 없습니다.";
        let reason = "실패 원인을 확인할수 없습니다.";

        if (status.reason === "open_failed") {
            notice = "카메라 영상을 열 수 없습니다.";
            reason = "영상 스트림을 열지 못했습니다.";
        } else if (status.reason === "read_failed") {
            notice = "카메라 영상수신이 중단됐습니다.";
            reason = "영상 프레임을 읽지 못했습니다.";
        }

        return {
            notice,
            changedAt: status.changed_at ?? "",
            reason,
        };
    }
/**
 * 카메라 ID로 수동 재연결을 한 번 요청합니다.
 *
 * @param {string} cameraId 재연결할 카메라의 ID
 * @returns {Promise<{accepted: boolean}>} 재연결 요청 접수 결과
 */
export async function requestCameraReconnect(cameraId) {
    const response = await fetch(
        `/api/monitoring/cameras/${encodeURIComponent(cameraId)}/reconnect`,
        { method: "POST" }
    );

    if (!response.ok) {
        const result = await response.json().catch(() => null);
        throw new Error(
            result?.error ?? `재연결 요청에 실패했습니다. (HTTP ${response.status})`
        );
    }

    return response.json();
  }



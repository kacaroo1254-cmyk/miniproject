import { createApiClient } from "./api_client.js";
import { initCameraControls } from "./camera_controls.js";
import { createCameraView } from "./camera_view.js";
import { fetchCamerasStatuses } from "./monitoring.js";

const root = document.querySelector(".shell");
const message = root.querySelector("#message");
const showError = (error) => { message.textContent = error.message; };
const api = createApiClient(root.dataset);
const view = createCameraView(root.querySelector("#stage"), api, showError);
initCameraControls(root, api, view, showError).catch(showError);
setInterval(() => view.refreshRecords().catch(() => {}), 2000);

const refreshMonitoringButton = root.querySelector("#refresh-monitoring");

/**
 * 갱신 버튼을 눌렀을 때 카메라 상태를 한 번 조회합니다.
 * 조회 결과는 콘솔에서 확인하고, 실패하면 기존 화면 메시지에 표시합니다.
 *
 * @returns {Promise<void>}
 */
async function refreshMonitoring() {
  try {
    const statuses = await fetchCamerasStatuses();
    console.log("카메라 상태", statuses);
  } catch (error) {
    showError(error);
  }
}

refreshMonitoringButton.addEventListener("click", refreshMonitoring);

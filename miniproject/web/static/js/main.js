import { createApiClient } from "./api_client.js";
import { initCameraControls } from "./camera_controls.js";
import { createCameraView } from "./camera_view.js";

const root = document.querySelector(".shell");
const message = root.querySelector("#message");
const showError = (error) => { message.textContent = error.message; };
const api = createApiClient(root.dataset);
const view = createCameraView(root.querySelector("#stage"), api, showError);
initCameraControls(root, api, view, showError).catch(showError);
setInterval(() => view.refreshRecords().catch(() => {}), 2000);

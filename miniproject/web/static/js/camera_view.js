import { cameraStatusEvents, fetchCamerasStatuses, getMonitoringMessage, requestCameraReconnect } from "./monitoring.js";

export function createCameraView(stage, api, onError) {
  function show(names) {
    stage.replaceChildren();
    if (!names.length) {
      const empty = document.createElement("p");
      empty.className = "empty";
      empty.textContent = "카메라를 등록하거나 목록에서 고르세요.";
      stage.append(empty);
      return;
    }

    for (const name of names) {

      const card = document.createElement("figure");
      card.className = "camera";
      card.dataset.cameraName = name;
      const image = document.createElement("img");
      image.alt = name + " 영상";
      const caption = document.createElement("figcaption");
      caption.textContent = name;
      image.addEventListener("error", () => {
        caption.textContent = name + " · 영상을 열지 못했습니다";
      });
      image.src = api.video(name);

      const videoArea = document.createElement("div");
      videoArea.className = "camera-video";

      const statusNotice = document.createElement("p");
      statusNotice.className = "camera-status-notice";
      statusNotice.hidden = true;
      videoArea.append(image, statusNotice);

      const statusDetails = document.createElement("p");
      statusDetails.className = "camera-status-details";
      statusDetails.hidden = true;


      const button = document.createElement("button");
      button.type = "button";
      button.className = "rec";
      button.dataset.name = name;
      button.textContent = "녹화 상태 확인 중";
      button.disabled = true;
      button.addEventListener("click", async () => {
        button.disabled = true;
        button.dataset.saving = "true";
        try {
          const result = await api.record(name, !button.classList.contains("on"));
          updateButton(button, result);
        } catch (error) {
          onError(error);
        } finally {
          delete button.dataset.saving;
          button.disabled = false;
        }
        refreshRecords().catch(onError);
      });
       const reconnectButton = document.createElement("button");
       reconnectButton.type = "button";
       reconnectButton.className = "camera-reconnect";
       reconnectButton.textContent = "다시연결";

       reconnectButton.addEventListener("click", async () => {
         reconnectButton.disabled = true;
         reconnectButton.textContent = "재연결 요청중..."
         try {
           let cameraId = card.dataset.cameraId;

           if (!cameraId) {
             const statuses = await fetchCamerasStatuses();
             const camera = Object.entries(statuses).find(
               ([, status]) => status.name === card.dataset.cameraName
             );

             if (!camera) {
               throw new Error("카메라 ID를 찾을 수 없습니다.");
             }

             cameraId = camera[0];
             card.dataset.cameraId = cameraId;
           }

           await requestCameraReconnect(cameraId);

           const videoUrl = new URL(api.video(name), window.location.href);
           videoUrl.searchParams.set("_refresh", Date.now().toString());
           image.src = videoUrl.href;
           reconnectButton.textContent = "재연결 요청 접수됨"
         } catch (error) {
           reconnectButton.textContent = "다시 연결"
           onError(error);
         } finally {
           reconnectButton.disabled = false;
         }
       });
      card.append(videoArea, caption, statusDetails, button, reconnectButton);
      stage.append(card);
    }
    refreshRecords().catch(onError);
  }

  function updateButton(button, info) {
    const recording = Boolean(info?.recording);
    button.classList.toggle("on", recording);
    if (recording) button.textContent = "■ 녹화 중 (누르면 정지)";
    else if (info?.file) button.textContent = "● 녹화 (마지막 " + info.file + ")";
    else button.textContent = "● 녹화";
  }

  async function refreshRecords() {
    const buttons = stage.querySelectorAll(".rec");
    const records = await api.records();
    for (const button of buttons) {
      const info = records[button.dataset.name];
      if (button.dataset.saving || !info) continue;
      button.disabled = false;
      updateButton(button, info);
    }
  }

     /**
     * 조회한 카메라 상태를 각 카드의 영상 안내와 하단 상세 문구에 반영합니다.
     * 카드에 ID가 없으면 이름으로 찾아 저장하고, 이후에는 ID로 상태를 조회합니다.
     *
     * @param {Object} statuses 카메라 ID별 연결 상태 응답
     * @returns {void}
     */
    function applyMonitoringStatuses(statuses) {
      const idsByName = new Map(
          Object.entries(statuses).map(([cameraId, status]) => [status.name, cameraId])
      );
      for (const card of stage.querySelectorAll(".camera")) {
        const cameraId =
            card.dataset.cameraId ?? idsByName.get(card.dataset.cameraName);
        const status = statuses[cameraId];
        const notice = card.querySelector(".camera-status-notice");
        const details = card.querySelector(".camera-status-details");

        if (!status) {
          notice.hidden = true;
          details.hidden = true;
          continue;
        }
        card.dataset.cameraId = cameraId;
        card.querySelector("figcaption").textContent = status.name;

        const message = getMonitoringMessage(status);
        notice.textContent = message.notice;
        notice.hidden = !message.notice;

        details.textContent = [message.changedAt, message.reason]
            .filter(Boolean)
            .join(" · ");
        details.hidden = !details.textContent;
      }
    }

    cameraStatusEvents.addEventListener("updated", (event) => {
      applyMonitoringStatuses(event.detail);
    });

    return {show, refreshRecords, applyMonitoringStatuses};
}



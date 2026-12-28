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
      const image = document.createElement("img");
      image.alt = name + " 영상";
      const caption = document.createElement("figcaption");
      caption.textContent = name;
      image.addEventListener("error", () => {
        caption.textContent = name + " · 영상을 열지 못했습니다";
      });
      image.src = api.video(name);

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
      card.append(image, caption, button);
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

  return { show, refreshRecords };
}

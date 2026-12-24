export async function initCameraControls(root, api, view, showError) {
  const form = root.querySelector("#add-form");
  const nameInput = root.querySelector("#name");
  const addressInput = root.querySelector("#address");
  const message = root.querySelector("#message");
  const picker = root.querySelector("#picker");
  const removeButton = root.querySelector("#remove");
  const allButton = root.querySelector("#all");
  const count = root.querySelector("#count");
  const submitButton = form.querySelector("button");
  let cameraNames = [];

  async function loadCameras() {
    cameraNames = await api.names();
    picker.replaceChildren(new Option("카메라를 고르세요", ""));
    for (const name of cameraNames) picker.add(new Option(name, name));
    picker.disabled = cameraNames.length === 0;
    removeButton.disabled = cameraNames.length === 0;
    allButton.disabled = cameraNames.length === 0;
    count.textContent = "카메라 " + cameraNames.length + "대";
  }

  picker.addEventListener("change", () => view.show(picker.value ? [picker.value] : []));
  allButton.addEventListener("click", () => {
    picker.value = "";
    view.show(cameraNames);
  });

  removeButton.addEventListener("click", async () => {
    const name = picker.value;
    if (!name) {
      message.textContent = "삭제할 카메라를 목록에서 먼저 고르세요.";
      return;
    }
    if (!confirm(name + " 카메라를 삭제할까요?")) return;
    try {
      await api.remove(name);
      await loadCameras();
      view.show(cameraNames);
      message.textContent = name + " 삭제 완료";
    } catch (error) {
      showError(error);
    }
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    submitButton.disabled = true;
    try {
      const result = await api.add(nameInput.value.trim(), addressInput.value.trim());
      await loadCameras();
      picker.value = result.name;
      view.show([result.name]);
      message.textContent = result.name + " 등록 완료";
    } catch (error) {
      showError(error);
    } finally {
      submitButton.disabled = false;
    }
  });

  view.show([]);
  await loadCameras();
  view.show(cameraNames);
}

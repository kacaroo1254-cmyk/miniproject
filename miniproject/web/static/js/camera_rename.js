const form = document.querySelector("#camera-rename-form");
if (form) {
  const picker = form.querySelector("#camera-rename-id");
  const input = form.querySelector("#camera-rename-name");
  const message = document.querySelector("#message");
  const submit = form.querySelector("button[type=submit]");

  picker.addEventListener("change", () => {
    input.value = picker.value ? picker.selectedOptions[0].textContent : "";
    message.textContent = "";
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const option = picker.selectedOptions[0];
    if (!option?.value || submit.disabled) return;
    const url = form.dataset.renameUrl.replace("CAMERAID", encodeURIComponent(option.value));
    submit.disabled = true;
    picker.disabled = true;
    input.readOnly = true;
    message.textContent = "";
    try {
      const response = await fetch(url, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: input.value }),
      });
      const result = await response.json().catch(() => null);
      if (!response.ok || result?.camera_id !== option.value || typeof result?.name !== "string") {
        throw new Error(result?.error || "카메라 이름을 변경하지 못했습니다.");
      }
      option.textContent = result.name;
      input.value = result.name;
      message.textContent = result.name + " 이름으로 변경했습니다.";
    } catch (error) {
      message.textContent = error.message;
    } finally {
      submit.disabled = false;
      picker.disabled = false;
      input.readOnly = false;
    }
  });
}

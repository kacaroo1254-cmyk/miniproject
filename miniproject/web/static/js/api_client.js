export function createApiClient(endpoints) {
  const cameraPath = (template, name) => template.replace("CAMERANAME", encodeURIComponent(name));

  async function request(url, fallback, method = "GET", body) {
    const options = { method };
    if (body !== undefined) {
      options.headers = { "Content-Type": "application/json" };
      options.body = JSON.stringify(body);
    }
    const response = await fetch(url, options);
    const result = await response.json().catch(() => null);
    if (!response.ok || result === null) throw new Error(result?.error || fallback);
    return result;
  }

  return {
    names: () => request(endpoints.cameras, "카메라 목록을 불러오지 못했습니다."),
    add: (name, address) => request(endpoints.cameras, "등록하지 못했습니다.", "POST", { name, address }),
    remove: (name) => request(cameraPath(endpoints.remove, name), "삭제하지 못했습니다.", "DELETE"),
    records: () => request(endpoints.records, "녹화 상태를 불러오지 못했습니다."),
    record: (name, on) => request(cameraPath(endpoints.record, name), "녹화 상태를 변경하지 못했습니다.", "POST", { on }),
    video: (name) => cameraPath(endpoints.video, name),
  };
}

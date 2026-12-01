// Small wrapper around the FastAPI backend (proxied through Vite in dev).
async function request(path, options = {}) {
  const res = await fetch(path, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message =
      typeof body.detail === "string"
        ? body.detail
        : Array.isArray(body.detail) && body.detail[0]?.msg
          ? body.detail[0].msg
          : `Request failed (${res.status})`;
    throw new Error(message);
  }
  return body;
}

export const api = {
  config: () => request("/api/config"),
  newSample: () => request("/api/samples", { method: "POST" }),
  sampleImageUrl: (id) => `/api/samples/${id}.png`,
  solveSample: (sampleId) => {
    const form = new FormData();
    form.append("sample_id", sampleId);
    return request("/api/solve", { method: "POST", body: form });
  },
  solveFile: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/solve", { method: "POST", body: form });
  },
  verify: (provider, token) =>
    request("/api/verify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ provider, token }),
    }),
  identify: (markup) =>
    request("/api/identify", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ markup }),
    }),
  batchGenerate: (options) =>
    request("/api/batch/generate", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(options),
    }),
  batchUpload: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/batch/upload", { method: "POST", body: form });
  },
  formRuns: () => request("/api/forms/runs"),
  runForms: () => request("/api/forms/run", { method: "POST" }),
  formScreenshotUrl: (name) => `/api/forms/screenshot/${name}`,
  sampleCsvUrl: () => "/api/forms/sample-csv",
  runFormsCsv: (file) => {
    const form = new FormData();
    form.append("file", file);
    return request("/api/forms/run-csv", { method: "POST", body: form });
  },
  stats: () => request("/api/stats"),
  attempts: (limit = 25) => request(`/api/attempts?limit=${limit}`),
};

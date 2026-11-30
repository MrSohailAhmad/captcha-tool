// Small wrapper around the FastAPI backend (proxied through Vite in dev).
async function request(path, options = {}) {
  const res = await fetch(path, options);
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const message = typeof body.detail === "string" ? body.detail : `Request failed (${res.status})`;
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
  stats: () => request("/api/stats"),
  attempts: (limit = 25) => request(`/api/attempts?limit=${limit}`),
};

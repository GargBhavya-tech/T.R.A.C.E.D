const BASE = "http://localhost:8000";

async function get(path) {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`GET ${path} -> ${res.status}`);
  return res.json();
}

async function put(path, body) {
  const res = await fetch(`${BASE}${path}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`PUT ${path} -> ${res.status}`);
  return res.json();
}

export const api = {
  base: BASE,
  getNodes: () => get("/api/nodes"),
  getZones: (nodeId) => get(`/api/zones/${nodeId}`),
  putZones: (nodeId, zoneSet) => put(`/api/zones/${nodeId}`, zoneSet),
  getSensitivity: () => get("/api/sensitivity"),
  putSensitivity: (payload) => put("/api/sensitivity", payload),
  getTimeline: (nodeId) => get(`/api/timeline/${nodeId}`),
  getAllTimelines: () => get("/api/timeline"),
  getSignalHistory: (nodeId) => get(`/api/signal-history/${nodeId}`),
  getAlerts: (withinSeconds) =>
    get(`/api/alerts${withinSeconds ? `?within_seconds=${withinSeconds}` : ""}`),
  getAuditLog: () => get("/api/audit-log"),
  verifyAuditLog: () => get("/api/audit-log/verify"),
  getNodeMap: () => get("/api/node-map"),
  getSuppressionStats: () => get("/api/suppression-stats"),
  getSuppressionCounters: () => get("/api/suppression-counters"),
  getMetrics: () => get("/api/metrics"),
  liveFrameUrl: (nodeId, overlay = false) =>
    `${BASE}/api/live/${nodeId}/frame.jpg${overlay ? "?overlay=true" : ""}`,
  liveWsUrl: (nodeId, overlay = false) =>
    `${BASE.replace("http", "ws")}/ws/live/${nodeId}${overlay ? "?overlay=1" : ""}`,
  evidenceUrl: (filename) => `${BASE}/api/evidence/${filename}`,
};

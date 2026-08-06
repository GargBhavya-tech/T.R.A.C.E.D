// T.R.A.C.E.D Live API — connects to FastAPI backend at port 8000
const BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

async function _get(path) {
  const res = await fetch(`${BASE}${path}`);
  if (!res.ok) throw new Error(`GET ${path} → ${res.status}`);
  return res.json();
}

async function _put(path, body) {
  const res = await fetch(`${BASE}${path}`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`PUT ${path} → ${res.status}`);
  return res.json();
}

async function _post(path, body) {
  const res = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!res.ok) throw new Error(`POST ${path} → ${res.status}`);
  return res.json();
}

export const api = {
  base: BASE,

  // Nodes
  getNodes: () => _get("/api/nodes"),

  // Live frame — returns a URL directly (used as <img src={...}>)
  liveFrameUrl: (nodeId, overlay = false) =>
    `${BASE}/api/live/${nodeId}/frame.jpg${overlay ? "?overlay=1" : ""}`,

  // Live WebSocket URL for streaming frames
  liveWsUrl: (nodeId, overlay = false) => {
    const protocol = BASE.startsWith("https") ? "wss" : "ws";
    const host = BASE.replace(/^https?:\/\//, "");
    return `${protocol}://${host}/ws/live/${nodeId}${overlay ? "?overlay=1" : ""}`;
  },

  // Zones
  getZones: (nodeId) => _get(`/api/zones/${nodeId}`),
  putZones: (nodeId, zoneSet) => _put(`/api/zones/${nodeId}`, zoneSet),

  // Sensitivity
  getSensitivity: () => _get("/api/sensitivity"),
  putSensitivity: (payload) => _put("/api/sensitivity", payload),

  // Timeline
  getTimeline: (nodeId) => _get(`/api/timeline/${nodeId}`),
  getAllTimelines: () => _get("/api/timeline"),

  // Signal history
  getSignalHistory: (nodeId) => _get(`/api/signal-history/${nodeId}`),

  // Alerts
  getAlerts: (withinSeconds) => {
    const qs = withinSeconds ? `?within_seconds=${withinSeconds}` : "";
    return _get(`/api/alerts${qs}`);
  },

  // Audit log
  getAuditLog: () => _get("/api/audit-log"),
  verifyAuditLog: () => _get("/api/audit-log/verify"),

  // Node map
  getNodeMap: () => _get("/api/node-map"),

  // Suppression
  getSuppressionStats: () => _get("/api/suppression-stats"),
  getSuppressionCounters: () => _get("/api/suppression-counters"),

  // Metrics
  getMetrics: () => _get("/api/metrics"),
  resetMetrics: () => _post("/api/metrics/reset"),

  // Evidence frame image URL
  evidenceUrl: (filename) => `${BASE}/api/evidence/${filename}`,

  // Health
  getHealth: () => _get("/api/health"),
};

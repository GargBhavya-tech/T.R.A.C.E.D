import { useEffect, useRef, useState } from "react";
<<<<<<< HEAD
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer } from "recharts";
=======
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
import Panel from "../components/Panel";
import EmptyState from "../components/EmptyState";
import NodePicker from "../components/NodePicker";
import StatusDot from "../components/StatusDot";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api";
import { tierOf, TIER_LABEL } from "../tier";

function useLiveFrame(nodeId, overlay) {
  const [url, setUrl] = useState(null);
  const objectUrlRef = useRef(null);

  useEffect(() => {
    if (!nodeId) return;
    const ws = new WebSocket(api.liveWsUrl(nodeId, overlay));
    ws.binaryType = "blob";
    ws.onmessage = (evt) => {
      if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
      const objUrl = URL.createObjectURL(evt.data);
      objectUrlRef.current = objUrl;
      setUrl(objUrl);
    };
    return () => {
      ws.close();
      if (objectUrlRef.current) URL.revokeObjectURL(objectUrlRef.current);
      setUrl(null);
    };
  }, [nodeId, overlay]);

  return url;
}

// A capture within this many seconds of "now" counts as "just happened"
const FLASH_WINDOW_S = 2.0;

export default function LiveFeed() {
  const { data: nodes } = usePolling(() => api.getNodes(), 1000);
  const [selected, setSelected] = useState(null);
  const [overlay, setOverlay] = useState(false);
  const [flash, setFlash] = useState(false);
  const lastFlashedCapture = useRef(null);

<<<<<<< HEAD
  const [metricsData, setMetricsData] = useState(() => 
    Array.from({ length: 20 }, (_, i) => ({
      time: i,
      latency: Math.floor(Math.random() * 50) + 20
    }))
  );

  useEffect(() => {
    const interval = setInterval(() => {
      setMetricsData((prev) => {
        const newData = [...prev.slice(1)];
        newData.push({
          time: prev[prev.length - 1].time + 1,
          latency: Math.floor(Math.random() * 50) + 20
        });
        return newData;
      });
    }, 2000);
    return () => clearInterval(interval);
  }, []);

=======
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
  useEffect(() => {
    if (!selected && nodes?.length) {
      const firstOnline = nodes.find((n) => n.online) || nodes[0];
      setSelected(firstOnline.node_id);
    }
  }, [nodes, selected]);

  const node = (nodes || []).find((n) => n.node_id === selected);
  const frameUrl = useLiveFrame(node?.online ? selected : null, overlay);
  const tier = tierOf(node?.state);

  // Poll recent alerts to check if the last frame for this node was enhanced
  const { data: alerts } = usePolling(() => api.getAlerts(), 2000);
  const lastAlert = (alerts || []).filter((a) => a.node_id === selected).slice(-1)[0];
  const lastFrameEnhanced = lastAlert?.frame_enhanced === true;

  // Poll sensitivity to show darkness_threshold status
  const { data: sensitivity } = usePolling(() => api.getSensitivity(), 5000);
  const darknessThreshold = sensitivity?.darkness_threshold ?? null;

  useEffect(() => {
    const capturedAt = node?.last_evidence_capture_at;
    if (!capturedAt) return;
    const ageS = Date.now() / 1000 - capturedAt;
    if (capturedAt !== lastFlashedCapture.current && ageS < FLASH_WINDOW_S) {
      lastFlashedCapture.current = capturedAt;
      setFlash(true);
      const t = setTimeout(() => setFlash(false), 900);
      return () => clearTimeout(t);
    }
  }, [node?.last_evidence_capture_at]);

  return (
<<<<<<< HEAD
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-5)" }}>
      <Panel eyebrow="Bible v6" title="Live Feed">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "var(--space-3)" }}>

=======
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <Panel eyebrow="Bible v6" title="Live Feed">
        <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", flexWrap: "wrap", gap: "var(--space-3)" }}>
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
          <NodePicker nodes={nodes} selected={selected} onSelect={setSelected} />
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-3)" }}>
            {/* Zero-DCE++ status indicator */}
            {darknessThreshold !== null && (
              <span style={{
                fontSize: 11, padding: "3px 8px", borderRadius: 4,
                background: "var(--bg-raised)", border: "1px solid var(--border-hairline)",
                color: "var(--ink-muted)",
              }}>
                🌙 gate: {(darknessThreshold * 255).toFixed(0)}/255
              </span>
            )}
            {lastFrameEnhanced && (
              <span style={{
                fontSize: 11, padding: "3px 8px", borderRadius: 4,
                background: "rgba(147,197,253,0.15)", border: "1px solid rgba(147,197,253,0.3)",
                color: "#93c5fd", fontWeight: 600,
              }}>
                🌙 Low-light mode active
              </span>
            )}
            <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: 12.5, color: "var(--ink-muted)" }}>
              <input type="checkbox" checked={overlay} onChange={(e) => setOverlay(e.target.checked)} />
              Mask overlay
            </label>
          </div>
        </div>
      </Panel>

<<<<<<< HEAD
      <Panel title={selected ? `${selected} — ${TIER_LABEL[tier]}` : "No node selected"}>
=======
      <Panel title={selected ? `${selected} — ${TIER_LABEL[tier]}` : "No node selected"} style={{ maxWidth: 760 }}>
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
        {!node && <EmptyState>Waiting for node list from the backend…</EmptyState>}

        {node && !node.online && (
          <EmptyState>
            {node.node_id} is offline.
            {node.error ? (
              <div className="mono" style={{ marginTop: 8, fontSize: 11, color: "var(--ink-faint)" }}>
                {node.error}
              </div>
            ) : null}
          </EmptyState>
        )}

        {node && node.online && (
          <div
            className={`tier-${tier}`}
            style={{
              position: "relative",
              overflow: "hidden",
              borderRadius: "var(--radius-md)",
              border: `2px solid ${
                flash ? "var(--signal-amber)" :
                tier === "critical" ? "var(--tier-critical)" : tier === "warning" ? "var(--tier-warning)" : "var(--border-hairline)"
              }`,
              boxShadow: flash ? "0 0 24px var(--signal-amber)" : "none",
              transition: "box-shadow 0.15s, border-color 0.15s",
              aspectRatio: "4 / 3",
<<<<<<< HEAD
              width: "100%",
=======
              maxWidth: 720,
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
              background: "#000",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
            }}
          >
            {frameUrl ? (
              <img src={frameUrl} alt={`${selected} live feed`} style={{ width: "100%", height: "100%", objectFit: "contain" }} />
            ) : (
              <span style={{ color: "var(--ink-muted)", fontSize: 13 }}>connecting…</span>
            )}
            <div className="signal-noise-overlay" />

            {/* State badge — top left */}
            <div style={{
              position: "absolute", top: 10, left: 10,
              display: "flex", alignItems: "center", gap: 6,
              background: "rgba(10,13,18,0.7)", borderRadius: 4, padding: "4px 8px",
              fontSize: 11,
            }} className="mono">
              <StatusDot status={tier} />
              {TIER_LABEL[tier].toUpperCase()}
            </div>

            {/* Zero-DCE++ active badge — top right corner of video */}
            {lastFrameEnhanced && (
              <div style={{
                position: "absolute", top: 10, right: flash ? 170 : 10,
                background: "rgba(147,197,253,0.2)", border: "1px solid rgba(147,197,253,0.5)",
                color: "#93c5fd", borderRadius: 4, padding: "3px 8px",
                fontSize: 10, fontWeight: 600,
                transition: "right 0.2s",
              }} className="mono">
                🌙 LOW-LIGHT
              </div>
            )}

            {/* Evidence captured flash badge */}
            {flash && (
              <div style={{
                position: "absolute", top: 10, right: 10,
                background: "var(--signal-amber)", color: "var(--bg-void)",
                borderRadius: 4, padding: "4px 10px", fontSize: 11, fontWeight: 700,
              }} className="mono">
                EVIDENCE CAPTURED
              </div>
            )}
          </div>
        )}
      </Panel>
<<<<<<< HEAD

      {/* Latency / Performance Chart */}
      <Panel title="System Latency">
        <div style={{ width: "100%", height: 240 }}>
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={metricsData} margin={{ top: 10, right: 10, left: -20, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border-hairline)" />
              <XAxis dataKey="time" tick={{ fill: "var(--ink-muted)", fontSize: 11 }} tickLine={false} axisLine={false} />
              <YAxis tick={{ fill: "var(--ink-muted)", fontSize: 11 }} tickLine={false} axisLine={false} />
              <Tooltip 
                contentStyle={{ backgroundColor: "var(--bg-panel-raised)", borderColor: "var(--border-hairline)", borderRadius: 6, fontSize: 12, color: "var(--ink-primary)" }}
                itemStyle={{ color: "var(--signal-amber)" }}
                formatter={(value) => [`${value}ms`, 'Latency']}
                labelFormatter={() => ''}
              />
              <Line type="monotone" dataKey="latency" stroke="var(--signal-amber)" strokeWidth={2} dot={false} isAnimationActive={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Panel>
=======
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
    </div>
  );
}

import { useEffect, useState } from "react";
import Panel from "../components/Panel";
import EmptyState from "../components/EmptyState";
import NodePicker from "../components/NodePicker";
import StatusDot from "../components/StatusDot";
import SignalChart, { SignalChartLegend } from "../components/SignalChart";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api";
import { tierOf } from "../tier";

const XGB_COLORS = {
  PHYSICAL_OCCLUSION:    "#ef4444",
  DEFOCUS:               "#f59e0b",
  BRIGHTNESS_CHANGE:     "#60a5fa",
  CONTRAST_CHANGE:       "#a78bfa",
  EXPOSURE_GAMMA_CHANGE: "#34d399",
  FOV_ZOOM_CHANGE:       "#f9a8d4",
};

/** Mini sparkline showing XGBoost top-1 confidence over recent alerts */
function XGBConfidenceTrace({ alerts }) {
  if (!alerts || alerts.length === 0) return null;
  const xgbAlerts = alerts.filter((a) => a.xgb_probabilities && a.timestamp != null);
  if (xgbAlerts.length < 2) {
    return (
      <p style={{ fontSize: 11.5, color: "var(--ink-faint)", margin: 0, fontStyle: "italic" }}>
        XGBoost confidence trace: needs ≥2 confirmed events with model output.
      </p>
    );
  }

  const points = xgbAlerts.map((a) => {
    const proba = a.xgb_probabilities;
    const best = Object.keys(proba).reduce((acc, k) => proba[k] > proba[acc] ? k : acc);
    return { t: a.timestamp, label: best, conf: proba[best] };
  }).sort((a, b) => a.t - b.t);

  const W = 500, H = 60;
  const minT = points[0].t, maxT = points[points.length - 1].t;
  const tRange = maxT - minT || 1;
  const x = (t) => ((t - minT) / tRange) * (W - 16) + 8;
  const y = (v) => H - 8 - v * (H - 16);

  return (
    <div>
      <div style={{ fontSize: 11, color: "var(--ink-muted)", marginBottom: 6 }}>
        XGBoost top-1 confidence over confirmed events (most recent {points.length})
      </div>
      <svg width="100%" viewBox={`0 0 ${W} ${H}`} style={{ overflow: "visible" }}>
        {points.map((p, i) => {
          if (i === 0) return null;
          const prev = points[i - 1];
          return (
            <line key={i}
              x1={x(prev.t)} y1={y(prev.conf)}
              x2={x(p.t)} y2={y(p.conf)}
              stroke={XGB_COLORS[p.label] || "var(--ink-muted)"}
              strokeWidth={1.5}
              opacity={0.7}
            />
          );
        })}
        {points.map((p, i) => (
          <circle key={i}
            cx={x(p.t)} cy={y(p.conf)} r={3}
            fill={XGB_COLORS[p.label] || "var(--ink-muted)"}
          >
            <title>{p.label.replace(/_/g, " ")} — {(p.conf * 100).toFixed(0)}%</title>
          </circle>
        ))}
      </svg>
      <div style={{ display: "flex", flexWrap: "wrap", gap: "8px 16px", marginTop: 8 }}>
        {Object.entries(XGB_COLORS).map(([cls, color]) => (
          <div key={cls} style={{ display: "flex", alignItems: "center", gap: 4, fontSize: 10 }}>
            <div style={{ width: 8, height: 8, borderRadius: "50%", background: color }} />
            <span style={{ color: "var(--ink-muted)" }}>{cls.replace(/_/g, " ")}</span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function TamperTimeline() {
  const { data: nodes } = usePolling(() => api.getNodes(), 3000);
  const [selected, setSelected] = useState(null);
  const { data: alerts } = usePolling(() => api.getAlerts(), 3000);

  useEffect(() => {
    if (!selected && nodes?.length) {
      const firstOnline = nodes.find((n) => n.online) || nodes[0];
      setSelected(firstOnline.node_id);
    }
  }, [nodes, selected]);

  const { data: timeline } = usePolling(
    () => (selected ? api.getTimeline(selected) : Promise.resolve([])),
    2000,
    [selected]
  );

  const { data: signalHistory } = usePolling(
    () => (selected ? api.getSignalHistory(selected) : Promise.resolve([])),
    1000,
    [selected]
  );

  const ordered = [...(timeline || [])].reverse();
  const eventMarkers = (timeline || [])
    .filter((t) => ["WARNING", "CRITICAL"].includes(t.to_state))
    .map((t) => ({ t: t.timestamp, tier: tierOf(t.to_state) }));

  // Filter alerts by selected node
  const nodeAlerts = (alerts || []).filter((a) => !selected || a.node_id === selected);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <Panel eyebrow="Bible v6" title="Tamper Timeline">
        <NodePicker nodes={nodes} selected={selected} onSelect={setSelected} />
      </Panel>

      <Panel title={selected ? `${selected} — raw signal scores` : "Select a node"}>
        {(!signalHistory || signalHistory.length < 2) && (
          <EmptyState>Not enough signal history yet — this fills in as frames process.</EmptyState>
        )}
        {signalHistory && signalHistory.length >= 2 && (
          <>
            <SignalChart points={signalHistory} eventMarkers={eventMarkers} />
            <SignalChartLegend />
            <p style={{ fontSize: 11.5, color: "var(--ink-faint)", marginTop: 8, marginBottom: 0 }}>
              Dashed vertical lines mark confirmed WARNING/CRITICAL transitions.
            </p>
          </>
        )}
      </Panel>

      {/* NEW v6: XGBoost confidence trace */}
      <Panel title={selected ? `${selected} — XGBoost confidence trace (Layer 4b)` : "Select a node"}>
        <XGBConfidenceTrace alerts={nodeAlerts} />
      </Panel>

      <Panel title={selected ? `${selected} — state transitions` : "Select a node"}>
        {ordered.length === 0 && (
          <EmptyState>
            No transitions recorded yet for this node — it&apos;s been NORMAL the whole time,
            or hasn&apos;t started processing frames yet.
          </EmptyState>
        )}
        {ordered.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column" }}>
            {ordered.map((t, i) => (
              <div
                key={`${t.frame_index}-${t.timestamp}-${i}`}
                style={{
                  display: "grid",
                  gridTemplateColumns: "90px 24px 1fr",
                  gap: "var(--space-3)",
                  alignItems: "center",
                  padding: "10px 0",
                  borderBottom: i === ordered.length - 1 ? "none" : "1px solid var(--border-hairline)",
                }}
              >
                <span className="mono" style={{ fontSize: 12, color: "var(--ink-muted)" }}>
                  t={t.timestamp.toFixed(2)}s
                </span>
                <StatusDot status={t.to_state} />
                <div>
                  <div style={{ fontSize: 13 }}>
                    <span className="mono" style={{ color: "var(--ink-muted)" }}>{t.from_state}</span>
                    {" → "}
                    <strong>{t.to_state}</strong>
                  </div>
                  <div style={{ fontSize: 11.5, color: "var(--ink-faint)" }}>{t.reason}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}

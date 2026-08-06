import Panel from "../components/Panel";
import EmptyState from "../components/EmptyState";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api";

const XGB_CLASS_COLORS = {
  PHYSICAL_OCCLUSION:    "var(--tier-critical)",
  DEFOCUS:               "var(--signal-amber)",
  BRIGHTNESS_CHANGE:     "#7db5ff",
  CONTRAST_CHANGE:       "#a78bfa",
  EXPOSURE_GAMMA_CHANGE: "#34d399",
  FOV_ZOOM_CHANGE:       "#f9a8d4",
};

function Stat({ label, value, unit }) {
  return (
    <div>
      <div style={{ fontSize: 11, color: "var(--ink-muted)", marginBottom: 2 }}>{label}</div>
      <div className="mono" style={{ fontSize: 22, color: value == null ? "var(--ink-faint)" : "var(--ink-primary)" }}>
        {value == null ? "—" : value}
        {value != null && unit && <span style={{ fontSize: 13, color: "var(--ink-muted)", marginLeft: 4 }}>{unit}</span>}
      </div>
    </div>
  );
}

function XGBClassTable({ alerts }) {
  // Aggregate XGBoost top-1 picks from alert history
  if (!alerts || alerts.length === 0) return null;
  const xgbAlerts = alerts.filter((a) => a.xgb_probabilities);
  if (xgbAlerts.length === 0) {
    return (
      <div style={{ fontSize: 12, color: "var(--ink-faint)", fontStyle: "italic" }}>
        No XGBoost predictions yet — run scripts/train_xgboost.py then reload the pipeline.
      </div>
    );
  }

  // Count top-1 picks per class
  const classCounts = {};
  const classProbs = {};
  for (const a of xgbAlerts) {
    const proba = a.xgb_probabilities;
    const best = Object.keys(proba).reduce((acc, k) => proba[k] > proba[acc] ? k : acc);
    classCounts[best] = (classCounts[best] || 0) + 1;
    classProbs[best] = (classProbs[best] || []).concat(proba[best]);
  }

  const classes = Object.keys(classCounts).sort((a, b) => classCounts[b] - classCounts[a]);
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 8 }}>
      <div style={{ fontSize: 11, color: "var(--ink-muted)", marginBottom: 4 }}>
        Based on {xgbAlerts.length} confirmed event(s) with XGBoost output
      </div>
      {classes.map((cls) => {
        const probs = classProbs[cls];
        const avgProb = probs.reduce((s, v) => s + v, 0) / probs.length;
        return (
          <div key={cls} style={{ display: "grid", gridTemplateColumns: "1fr 60px 60px", gap: 8, alignItems: "center" }}>
            <div style={{ fontSize: 12, color: XGB_CLASS_COLORS[cls] || "var(--ink-primary)" }}>
              {cls.replace(/_/g, " ")}
            </div>
            <div className="mono" style={{ fontSize: 12, textAlign: "right" }}>{classCounts[cls]}×</div>
            <div className="mono" style={{ fontSize: 12, textAlign: "right", color: "var(--ink-muted)" }}>
              avg {(avgProb * 100).toFixed(0)}%
            </div>
          </div>
        );
      })}
    </div>
  );
}

export default function MetricsPanel() {
  const { data: metrics } = usePolling(() => api.getMetrics(), 3000);
  const { data: alerts } = usePolling(() => api.getAlerts(), 3000);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <Panel eyebrow="Bible v6" title="Metrics Panel">
        <p style={{ fontSize: 12.5, color: "var(--ink-muted)", margin: 0 }}>
          XGBoost ensemble output (Layer 4b) is shown alongside the classical confusion matrix.
          Precision/recall/F1 need a held-out evaluation harness — pending.
        </p>
      </Panel>

      <div style={{ display: "grid", gridTemplateColumns: "repeat(3, 1fr)", gap: "var(--space-4)" }}>
        <Panel title="Current thresholds">
          {metrics?.sensitivity ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
              <Stat label="EDR threshold" value={metrics.sensitivity.edr_threshold?.toFixed(4)} />
              <Stat label="Laplacian threshold" value={metrics.sensitivity.laplacian_threshold?.toFixed(1)} />
              <Stat label="Histogram confirm" value={metrics.sensitivity.histogram_confirm_threshold?.toFixed(3)} />
              <Stat
                label="🌙 Darkness threshold"
                value={metrics.sensitivity.darkness_threshold?.toFixed(4)}
              />
            </div>
          ) : (
            <EmptyState>Loading…</EmptyState>
          )}
        </Panel>

        <Panel title="Frames processed">
          {metrics?.node_frame_counts && Object.keys(metrics.node_frame_counts).length > 0 ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
              {Object.entries(metrics.node_frame_counts).map(([id, count]) => (
                <Stat key={id} label={id} value={count} unit="frames" />
              ))}
            </div>
          ) : (
            <EmptyState>No nodes processing yet.</EmptyState>
          )}
        </Panel>

        <Panel title="Hardware (ticket #2)">
          {metrics?.hardware_report ? (
            <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)" }}>
              <Stat label="Avg FPS" value={metrics.hardware_report.capture_loop?.avg_fps} />
              <Stat label="Avg CPU" value={metrics.hardware_report.capture_loop?.avg_cpu_percent} unit="%" />
            </div>
          ) : (
            <EmptyState>
              Run <code className="mono">scripts/hardware_check.py</code> to populate this.
            </EmptyState>
          )}
        </Panel>
      </div>

      {/* NEW v6: XGBoost ensemble summary */}
      <Panel title="XGBoost Layer 4b — class distribution">
        <XGBClassTable alerts={alerts} />
      </Panel>

      <Panel title="Evaluation metrics — pending #57">
        <div style={{ display: "grid", gridTemplateColumns: "repeat(5, 1fr)", gap: "var(--space-4)" }}>
          <Stat label="Precision" value={metrics?.evaluation_metrics?.precision} />
          <Stat label="Recall" value={metrics?.evaluation_metrics?.recall} />
          <Stat label="F1" value={metrics?.evaluation_metrics?.f1} />
          <Stat label="False positive rate" value={metrics?.evaluation_metrics?.false_positive_rate} />
          <Stat label="Avg detection latency" value={metrics?.evaluation_metrics?.avg_detection_latency_s} unit="s" />
        </div>
        <p style={{ fontSize: 11.5, color: "var(--ink-faint)", marginTop: "var(--space-3)", marginBottom: 0 }}>
          {metrics?.evaluation_metrics?.status}
          {metrics?.real_uhctd_tuning_available === false && " — also needs real UHCTD on disk (see README)."}
        </p>
      </Panel>
    </div>
  );
}

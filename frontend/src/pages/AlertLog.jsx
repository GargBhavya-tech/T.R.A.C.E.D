import { useState } from "react";
import Panel from "../components/Panel";
import EmptyState from "../components/EmptyState";
import StatusDot from "../components/StatusDot";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api";

const STATUS_LABEL = {
  COORDINATED_SABOTAGE: "Coordinated sabotage",
  CORRELATED_ANOMALY: "Correlated anomaly",
};

const XGB_CLASS_COLORS = {
  PHYSICAL_OCCLUSION:    "var(--tier-critical)",
  DEFOCUS:               "var(--signal-amber)",
  BRIGHTNESS_CHANGE:     "#60a5fa",
  CONTRAST_CHANGE:       "#a78bfa",
  EXPOSURE_GAMMA_CHANGE: "#34d399",
  FOV_ZOOM_CHANGE:       "#f9a8d4",
};

function XGBProbBar({ label, prob, isTop }) {
  const pct = (prob * 100).toFixed(1);
  return (
    <div style={{ marginBottom: 5 }}>
      <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, marginBottom: 2 }}>
        <span style={{
          color: isTop ? "var(--ink-primary)" : "var(--ink-muted)",
          fontWeight: isTop ? 600 : 400,
        }}>
          {label.replace(/_/g, " ")}
        </span>
        <span className="mono" style={{ color: XGB_CLASS_COLORS[label] || "var(--ink-muted)", fontSize: 11 }}>
          {pct}%
        </span>
      </div>
      <div style={{ height: 4, borderRadius: 2, background: "var(--border-hairline)", overflow: "hidden" }}>
        <div style={{
          height: "100%", width: `${pct}%`,
          background: XGB_CLASS_COLORS[label] || "var(--ink-muted)",
          borderRadius: 2, transition: "width 0.4s ease",
        }} />
      </div>
    </div>
  );
}

function XGBDetail({ xgb_probabilities, xgb_note, fssm_label }) {
  if (!xgb_probabilities) {
    return (
      <div style={{ fontSize: 11.5, color: "var(--ink-faint)", fontStyle: "italic" }}>
        XGBoost: CLASSICAL_ONLY — run scripts/train_xgboost.py to enable the ensemble.
      </div>
    );
  }
  const sorted = Object.entries(xgb_probabilities).sort(([, a], [, b]) => b - a);
  const topClass = sorted[0][0];
  const agrees = topClass === fssm_label;
  return (
    <div>
      <div style={{ display: "flex", gap: 8, alignItems: "center", marginBottom: 8 }}>
        <strong style={{ fontSize: 12, color: "var(--ink-primary)" }}>XGBoost Layer 4b</strong>
        <span style={{
          fontSize: 10, padding: "2px 6px", borderRadius: 3, fontWeight: 600,
          background: agrees ? "var(--tier-normal-dim)" : "var(--tier-critical-dim)",
          color: agrees ? "var(--tier-normal)" : "var(--tier-critical)",
        }}>
          {agrees ? "✓ agrees with FSSM" : "⚡ disagrees"}
        </span>
        {xgb_note && (
          <span className="mono" style={{ fontSize: 10, color: "var(--ink-muted)" }}>{xgb_note}</span>
        )}
      </div>
      {sorted.map(([label, prob]) => (
        <XGBProbBar key={label} label={label} prob={prob} isTop={label === topClass} />
      ))}
    </div>
  );
}

function VerifyBadge() {
  const { data } = usePolling(() => api.verifyAuditLog(), 5000);
  if (!data) return null;
  return (
    <span className="mono" style={{
      fontSize: 11, padding: "3px 8px", borderRadius: 4,
      background: data.valid ? "var(--tier-normal-dim)" : "var(--tier-critical-dim)",
      color: data.valid ? "var(--tier-normal)" : "var(--tier-critical)",
    }}>
      {data.valid ? "✓ chain verified" : "✗ chain broken"}
    </span>
  );
}

export default function AlertLog() {
  const { data: auditLog } = usePolling(() => api.getAuditLog(), 3000);
  const { data: alerts } = usePolling(() => api.getAlerts(), 2000);
  const [expandedHash, setExpandedHash] = useState(null);

  const alertsByChainHash = Object.fromEntries((alerts || []).map((a) => [a.chain_hash, a]));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <Panel eyebrow="Bible v6" title="Alert Log">
        <p style={{ fontSize: 12.5, color: "var(--ink-muted)", margin: 0 }}>
          Hash-chained audit log (<code className="mono">data/audit_log.csv</code>). Expanded rows
          show XGBoost ensemble output (Layer 4b) alongside the classical FSSM label.
        </p>
      </Panel>

      <Panel title={`Audit log — ${(auditLog || []).length} entries`} actions={<VerifyBadge />}>
        {(!auditLog || auditLog.length === 0) && <EmptyState>No audit entries yet.</EmptyState>}
        {auditLog && auditLog.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column" }}>
            {[...auditLog].reverse().map((row, i) => {
              const alert = alertsByChainHash[row.chain_hash];
              const expanded = expandedHash === row.chain_hash;
              return (
                <div key={row.chain_hash} style={{ borderBottom: i === auditLog.length - 1 ? "none" : "1px solid var(--border-hairline)" }}>
                  <div
                    onClick={() => setExpandedHash(expanded ? null : row.chain_hash)}
                    style={{
                      display: "grid",
                      gridTemplateColumns: "160px 130px 24px 1fr 90px",
                      gap: "var(--space-3)",
                      alignItems: "center",
                      padding: "10px 0",
                      cursor: alert ? "pointer" : "default",
                      fontSize: 12.5,
                    }}
                  >
                    <span className="mono" style={{ color: "var(--ink-muted)", fontSize: 11.5 }}>
                      {new Date(parseFloat(row.timestamp) * 1000).toLocaleTimeString()}
                    </span>
                    <span className="mono">{row.node_id}</span>
                    <StatusDot status={row.transition === "ALERT" ? "warning" : "normal"} />
                    <span>{row.transition}</span>
                    <span className="mono" style={{ fontSize: 10.5, color: "var(--ink-faint)" }} title={row.chain_hash}>
                      {row.chain_hash.slice(0, 10)}…
                    </span>
                  </div>

                  {expanded && alert && (
                    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-3)", padding: "0 0 var(--space-3) 0" }}>
                      {/* Evidence image + classical label row */}
                      <div style={{ display: "flex", gap: "var(--space-4)" }}>
                        {alert.evidence_filename && (
                          <div style={{ position: "relative", flexShrink: 0 }}>
                            <img
                              src={api.evidenceUrl(alert.evidence_filename)}
                              alt="evidence frame"
                              style={{ width: 160, borderRadius: "var(--radius-sm)", border: "1px solid var(--border-hairline)" }}
                            />
                            {alert.frame_enhanced && (
                              <span style={{
                                position: "absolute", bottom: 4, left: 4,
                                fontSize: 9, padding: "2px 5px", borderRadius: 3,
                                background: "rgba(0,0,0,0.75)", color: "#93c5fd",
                              }}>
                                🌙 Low-light
                              </span>
                            )}
                          </div>
                        )}
                        <div style={{ fontSize: 12, color: "var(--ink-muted)", display: "flex", flexDirection: "column", gap: 4 }}>
                          <div><strong style={{ color: "var(--ink-primary)" }}>Tamper type:</strong> {alert.tamper_type}</div>
                          <div><strong style={{ color: "var(--ink-primary)" }}>FSSM label:</strong> {alert.fssm_label || "—"}</div>
                          <div><strong style={{ color: "var(--ink-primary)" }}>Confidence:</strong> {(alert.confidence * 100).toFixed(0)}%</div>
                          {alert.correlation_status && (
                            <div>
                              <strong style={{ color: "var(--ink-primary)" }}>Correlation:</strong>{" "}
                              {STATUS_LABEL[alert.correlation_status] || alert.correlation_status}
                            </div>
                          )}
                          <div className="mono" style={{ fontSize: 10.5, wordBreak: "break-all" }}>
                            evidence sha256: {alert.evidence_hash}
                          </div>
                        </div>
                      </div>

                      {/* XGBoost Layer 4b probability bars */}
                      <div style={{
                        background: "var(--bg-raised)", borderRadius: "var(--radius-sm)",
                        padding: "var(--space-3)", border: "1px solid var(--border-hairline)",
                      }}>
                        <XGBDetail
                          xgb_probabilities={alert.xgb_probabilities}
                          xgb_note={alert.xgb_note}
                          fssm_label={alert.fssm_label}
                        />
                      </div>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Panel>
    </div>
  );
}

import { usePolling } from "../hooks/usePolling";
import { api } from "../api";
import { tierOf } from "../tier";
import { IconLive } from "./icons";
import StatusDot from "./StatusDot";

export default function TopStatusBar() {
  const { data: nodes, error } = usePolling(() => api.getNodes(), 3000);
  const { data: alerts } = usePolling(() => api.getAlerts(300), 5000);

  const online = (nodes || []).filter((n) => n.online).length;
  const total = (nodes || []).length;
  const worstTier = (nodes || []).reduce((worst, n) => {
    const t = tierOf(n.state);
    const rank = { offline: 0, normal: 1, warning: 2, critical: 3 };
    return rank[t] > rank[worst] ? t : worst;
  }, "offline");

  return (
    <header
      style={{
        height: "var(--topbar-height)",
        flexShrink: 0,
        display: "flex",
        alignItems: "center",
        justifyContent: "space-between",
        padding: "0 var(--space-5)",
        borderBottom: "1px solid rgba(0, 255, 204, 0.1)",
        background: "rgba(10, 10, 20, 0.4)",
        backdropFilter: "blur(12px)",
        WebkitBackdropFilter: "blur(12px)",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "var(--space-3)" }}>
        <div
          style={{
            width: 28, height: 28, borderRadius: 6,
            background: "var(--signal-amber)", color: "var(--bg-void)",
            display: "flex", alignItems: "center", justifyContent: "center",
            fontFamily: "var(--font-display)", fontWeight: 700, fontSize: 14,
          }}
        >
          T
        </div>
        <h1 style={{ fontSize: 16, letterSpacing: "0.02em" }}>T.R.A.C.E</h1>
      </div>

      <div
        style={{
          display: "flex",
          alignItems: "center",
          fontSize: 12.5,
          background: "var(--bg-panel-raised)",
          border: "1px solid var(--border-hairline)",
          borderRadius: "8px",
          padding: "0 4px",
          height: 36,
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 6, padding: "0 12px", borderRight: "1px solid var(--border-hairline)", color: error ? "var(--tier-critical)" : "var(--tier-normal)", height: "100%" }}>
          <StatusDot status={error ? "critical" : "normal"} size={9} />
          {error ? "backend unreachable" : "live"}
        </div>
        <div className="mono" style={{ display: "flex", alignItems: "center", gap: 6, padding: "0 12px", borderRight: "1px solid var(--border-hairline)", color: "var(--ink-muted)", height: "100%" }}>
          <StatusDot status={online > 0 && online === total ? "normal" : online === 0 ? "critical" : "warning"} size={9} />
          {online}/{total} nodes online
        </div>
        <div className="mono" style={{ display: "flex", alignItems: "center", padding: "0 12px", borderRight: "1px solid var(--border-hairline)", color: "var(--ink-muted)", height: "100%" }}>
          {(alerts || []).length} alerts · 5m
        </div>
        <div style={{ display: "flex", alignItems: "center", gap: 6, padding: "0 12px", height: "100%" }}>
          <StatusDot status={worstTier} size={9} />
          <span style={{ textTransform: "capitalize" }}>{worstTier}</span>
        </div>
      </div>

    </header>
  );
}

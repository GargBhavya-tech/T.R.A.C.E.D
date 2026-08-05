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
        borderBottom: "1px solid var(--border-hairline)",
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
        <h1 style={{ fontSize: 16, letterSpacing: "0.02em" }}>TamperGuard</h1>
      </div>

      <div style={{ display: "flex", alignItems: "center", gap: "var(--space-5)", fontSize: 12.5 }}>
        <span style={{ display: "flex", alignItems: "center", gap: 6, color: error ? "var(--tier-critical)" : "var(--signal-amber)" }}>
          <IconLive className={error ? undefined : "pulse-dot"} />
          {error ? "backend unreachable" : "live"}
        </span>
        <span className="mono" style={{ color: "var(--ink-muted)" }}>
          {online}/{total} nodes online
        </span>
        <span className="mono" style={{ color: "var(--ink-muted)" }}>
          {(alerts || []).length} alerts · 5m
        </span>
        <span style={{ display: "flex", alignItems: "center", gap: 6 }}>
          <StatusDot status={worstTier} size={9} />
          <span style={{ textTransform: "capitalize" }}>{worstTier}</span>
        </span>
      </div>
    </header>
  );
}

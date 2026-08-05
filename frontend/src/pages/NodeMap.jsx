import Panel from "../components/Panel";
import EmptyState from "../components/EmptyState";
import StatusDot from "../components/StatusDot";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api";
import { tierOf } from "../tier";

// Simple deterministic circular layout — good enough for a handful of
// demo nodes; a force-directed layout would be overkill for this scope.
function layout(nodes) {
  const n = nodes.length;
  const r = 140;
  const cx = 220;
  const cy = 180;
  return nodes.map((node, i) => {
    const angle = (2 * Math.PI * i) / Math.max(n, 1) - Math.PI / 2;
    return { ...node, x: cx + r * Math.cos(angle), y: cy + r * Math.sin(angle) };
  });
}

export default function NodeMap() {
  const { data: nodeMap } = usePolling(() => api.getNodeMap(), 2000);
  const nodes = layout(nodeMap?.nodes || []);
  const edges = nodeMap?.edges || [];

  const posOf = (id) => nodes.find((n) => n.node_id === id);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <Panel eyebrow="Ticket #53" title="Node Map">
        <p style={{ fontSize: 12.5, color: "var(--ink-muted)", margin: 0 }}>
          Adjacency comes from <code className="mono">data/node_config.json</code>'s
          <code className="mono"> adjacent_zone</code> grouping (#32). An edge only
          appears once two adjacent nodes' events have actually been matched (#33) and
          escalated (#35) — an empty map with no edges is the correct steady state.
        </p>
      </Panel>

      <Panel title="Live topology">
        {nodes.length === 0 && <EmptyState>Waiting for node map data…</EmptyState>}
        {nodes.length > 0 && (
          <svg viewBox="0 0 440 360" style={{ width: "100%", maxWidth: 500 }}>
            {edges.map((e, i) => {
              const a = posOf(e.node_a);
              const b = posOf(e.node_b);
              if (!a || !b) return null;
              const critical = e.status === "COORDINATED_SABOTAGE";
              return (
                <line
                  key={i}
                  x1={a.x} y1={a.y} x2={b.x} y2={b.y}
                  stroke={critical ? "var(--tier-critical)" : "var(--tier-warning)"}
                  strokeWidth={2.5}
                  strokeDasharray={critical ? undefined : "6 4"}
                />
              );
            })}
            {nodes.map((n) => {
              const tier = tierOf(n.status);
              const color =
                tier === "critical" ? "var(--tier-critical)" :
                tier === "warning" ? "var(--tier-warning)" :
                tier === "normal" ? "var(--tier-normal)" : "var(--tier-offline)";
              return (
                <g key={n.node_id}>
                  <circle cx={n.x} cy={n.y} r={26} fill="var(--bg-panel-raised)" stroke={color} strokeWidth={2.5} />
                  <circle cx={n.x} cy={n.y} r={4} fill={color} />
                  <text x={n.x} y={n.y + 42} textAnchor="middle" fill="var(--ink-muted)" fontSize="10.5" fontFamily="IBM Plex Mono, monospace">
                    {n.node_id.replace("node_", "")}
                  </text>
                </g>
              );
            })}
          </svg>
        )}
      </Panel>

      <Panel title="Nodes">
        <div style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          {(nodeMap?.nodes || []).map((n) => (
            <div key={n.node_id} style={{ display: "flex", alignItems: "center", gap: "var(--space-3)", fontSize: 13 }}>
              <StatusDot status={n.status} />
              <span className="mono">{n.node_id}</span>
              <span style={{ color: "var(--ink-muted)" }}>{n.status}</span>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}

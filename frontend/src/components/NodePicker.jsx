import StatusDot from "./StatusDot";

export default function NodePicker({ nodes, selected, onSelect }) {
  return (
    <div style={{ display: "flex", gap: "var(--space-2)", flexWrap: "wrap" }}>
      {(nodes || []).map((n) => (
        <button
          key={n.node_id}
          onClick={() => onSelect(n.node_id)}
          style={{
            display: "flex",
            alignItems: "center",
            gap: "var(--space-2)",
            padding: "6px 12px",
            borderRadius: "var(--radius-sm)",
            border: `1px solid ${selected === n.node_id ? "var(--signal-amber)" : "var(--border-hairline)"}`,
            background: selected === n.node_id ? "var(--bg-panel-raised)" : "transparent",
            color: "var(--ink-primary)",
            fontSize: 12.5,
          }}
        >
          <StatusDot status={n.online ? n.state : "offline"} />
          <span className="mono">{n.node_id}</span>
        </button>
      ))}
    </div>
  );
}

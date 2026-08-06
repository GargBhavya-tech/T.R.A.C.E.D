export default function EmptyState({ children, style }) {
  return (
    <div
      style={{
        display: "flex",
        flexDirection: "column",
        alignItems: "center",
        justifyContent: "center",
        padding: "var(--space-7) var(--space-6)",
        textAlign: "center",
        color: "var(--ink-muted)",
        fontSize: 13,
        border: "1px dashed rgba(255, 255, 255, 0.1)",
        borderRadius: "var(--radius-md)",
        background: "rgba(255, 255, 255, 0.02)",
        minHeight: 180,
        ...style,
      }}
    >
      {children}
    </div>
  );
}

export default function EmptyState({ children }) {
  return (
    <div
      style={{
        padding: "var(--space-6)",
        textAlign: "center",
        color: "var(--ink-muted)",
        fontSize: 13,
        border: "1px dashed var(--border-hairline)",
        borderRadius: "var(--radius-sm)",
      }}
    >
      {children}
    </div>
  );
}

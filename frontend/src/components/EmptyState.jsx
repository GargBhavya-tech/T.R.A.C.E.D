<<<<<<< HEAD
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
=======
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
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
      }}
    >
      {children}
    </div>
  );
}

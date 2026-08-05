export default function Panel({ title, eyebrow, actions, children, style }) {
  return (
    <section
      style={{
        background: "var(--bg-panel)",
        border: "1px solid var(--border-hairline)",
        borderRadius: "var(--radius-md)",
        padding: "var(--space-4)",
        ...style,
      }}
    >
      {(title || actions) && (
        <div
          style={{
            display: "flex",
            alignItems: "baseline",
            justifyContent: "space-between",
            marginBottom: "var(--space-3)",
          }}
        >
          <div>
            {eyebrow && (
              <div
                className="mono"
                style={{
                  fontSize: 11,
                  letterSpacing: "0.08em",
                  color: "var(--ink-muted)",
                  textTransform: "uppercase",
                  marginBottom: 2,
                }}
              >
                {eyebrow}
              </div>
            )}
            {title && <h2 style={{ fontSize: 16 }}>{title}</h2>}
          </div>
          {actions}
        </div>
      )}
      {children}
    </section>
  );
}

export default function Panel({ title, eyebrow, actions, children, style }) {
  return (
    <section
      className="panel-card"
      style={{
        background: "var(--bg-panel-raised)",
        border: "1px solid var(--border-hairline)",
        borderRadius: "12px", /* refined border-radius */
        padding: "var(--space-5)", /* standardized padding */
        boxShadow: "0 4px 20px rgba(0, 0, 0, 0.4), 0 1px 3px rgba(0, 0, 0, 0.2)", /* subtle depth */
        display: "flex",
        flexDirection: "column",
        gap: "var(--space-4)", /* consistent gap between header and content */
        ...style,
      }}
    >
      {(title || actions) && (
        <div
          style={{
            display: "flex",
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
            {eyebrow && (
              <div
                className="mono"
                style={{
                  fontSize: 11,
                  letterSpacing: "0.08em",
                  color: "var(--ink-muted)",
                  textTransform: "uppercase",
                }}
              >
                {eyebrow}
              </div>
            )}
            {title && <h2 style={{ fontSize: 18, color: "var(--ink-primary)" }}>{title}</h2>}
          </div>
          {actions}
        </div>
      )}
      <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
        {children}
      </div>
    </section>
  );
}

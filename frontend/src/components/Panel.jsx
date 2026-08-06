export default function Panel({ title, eyebrow, actions, children, style }) {
  return (
    <section
<<<<<<< HEAD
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
=======
      style={{
        background: "var(--bg-panel)",
        border: "1px solid var(--border-hairline)",
        borderRadius: "var(--radius-md)",
        padding: "var(--space-4)",
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
        ...style,
      }}
    >
      {(title || actions) && (
        <div
          style={{
            display: "flex",
<<<<<<< HEAD
            alignItems: "center",
            justifyContent: "space-between",
          }}
        >
          <div style={{ display: "flex", flexDirection: "column", gap: "4px" }}>
=======
            alignItems: "baseline",
            justifyContent: "space-between",
            marginBottom: "var(--space-3)",
          }}
        >
          <div>
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
            {eyebrow && (
              <div
                className="mono"
                style={{
                  fontSize: 11,
                  letterSpacing: "0.08em",
                  color: "var(--ink-muted)",
                  textTransform: "uppercase",
<<<<<<< HEAD
=======
                  marginBottom: 2,
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
                }}
              >
                {eyebrow}
              </div>
            )}
<<<<<<< HEAD
            {title && <h2 style={{ fontSize: 18, color: "var(--ink-primary)" }}>{title}</h2>}
=======
            {title && <h2 style={{ fontSize: 16 }}>{title}</h2>}
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
          </div>
          {actions}
        </div>
      )}
<<<<<<< HEAD
      <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
        {children}
      </div>
=======
      {children}
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
    </section>
  );
}

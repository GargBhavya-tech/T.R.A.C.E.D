import BorderGlow from "./BorderGlow";

export default function Panel({ title, eyebrow, actions, children, style }) {
  return (
    <BorderGlow
      edgeSensitivity={30}
      glowColor="45 90 60"
      backgroundColor="var(--bg-panel-raised)"
      borderRadius={12}
      glowRadius={30}
      glowIntensity={1.0}
      coneSpread={25}
      animated={false}
      colors={['#f59e0b', '#fbbf24', '#d97706']}
      style={{
        padding: "var(--space-5)",
        gap: "var(--space-4)",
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
    </BorderGlow>
  );
}


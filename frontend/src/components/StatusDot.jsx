import { tierOf } from "../tier";

const COLOR = {
  normal: "var(--tier-normal)",
  warning: "var(--tier-warning)",
  critical: "var(--tier-critical)",
  offline: "var(--tier-offline)",
};

export default function StatusDot({ status, size = 8 }) {
  const tier = tierOf(status);
  const pulsing = tier === "warning" || tier === "critical";
  return (
    <span
      className={pulsing ? "pulse-dot" : undefined}
      style={{
        display: "inline-block",
        width: size,
        height: size,
        borderRadius: "50%",
        background: COLOR[tier],
        boxShadow: pulsing ? `0 0 8px ${COLOR[tier]}` : "none",
        flexShrink: 0,
      }}
    />
  );
}

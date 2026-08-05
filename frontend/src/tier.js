// Maps every status string the backend can send into one of four visual
// tiers. Kept in one place so a new status value only needs handling here.
export function tierOf(status) {
  if (!status) return "offline";
  const s = status.toUpperCase();
  if (["CRITICAL", "COORDINATED_SABOTAGE"].includes(s)) return "critical";
  if (["WARNING", "CANDIDATE", "CORRELATED_ANOMALY", "MAINTENANCE_TICKET"].includes(s))
    return "warning";
  if (["NORMAL", "COOLDOWN", "RESOLVED"].includes(s)) return "normal";
  if (["OFFLINE", "STARTING"].includes(s)) return "offline";
  return "offline";
}

export const TIER_LABEL = {
  normal: "Normal",
  warning: "Warning",
  critical: "Critical",
  offline: "Offline",
};

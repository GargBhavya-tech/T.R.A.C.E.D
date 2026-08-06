import { NavLink } from "react-router-dom";
import {
  IconFeed, IconZone, IconSliders, IconTimeline,
  IconAlert, IconMap, IconSuppression, IconMetrics,
} from "./icons";

const NAV = [
  { to: "/dashboard/live-feed", label: "Live Feed", Icon: IconFeed },
  { to: "/dashboard/zone-editor", label: "Zone Editor", Icon: IconZone },
  { to: "/dashboard/sensitivity", label: "Sensitivity", Icon: IconSliders },
  { to: "/dashboard/timeline", label: "Tamper Timeline", Icon: IconTimeline },
  { to: "/dashboard/alerts", label: "Alert Log", Icon: IconAlert },
  { to: "/dashboard/node-map", label: "Node Map", Icon: IconMap },
  { to: "/dashboard/suppression", label: "Suppression Stats", Icon: IconSuppression },
  { to: "/dashboard/metrics", label: "Metrics", Icon: IconMetrics },
];

export default function Sidebar() {
  return (
    <nav
      style={{
        width: "var(--sidebar-width)",
        flexShrink: 0,
        borderRight: "1px solid rgba(0, 255, 204, 0.1)",
        display: "flex",
        flexDirection: "column",
        padding: "var(--space-3)",
        gap: 2,
        background: "rgba(10, 10, 20, 0.4)",
        backdropFilter: "blur(12px)",
        WebkitBackdropFilter: "blur(12px)",
      }}
    >
      {NAV.map(({ to, label, Icon }) => (
        <NavLink
          key={to}
          to={to}
          className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`}
          style={({ isActive }) => ({
            display: "flex",
            alignItems: "center",
            gap: "12px",
            padding: "10px 12px",
            borderRadius: "6px",
            textDecoration: "none",
            color: isActive ? "var(--bg-void)" : "var(--ink-muted)",
            background: isActive ? "var(--signal-amber)" : "transparent",
            fontWeight: isActive ? 600 : 500,
            fontSize: 13,
            transition: "background 0.15s, color 0.15s",
          })}
        >
          <Icon style={{ flexShrink: 0 }} />
          {label}
        </NavLink>
      ))}
    </nav>
  );
}

import { NavLink } from "react-router-dom";
import {
  IconFeed, IconZone, IconSliders, IconTimeline,
  IconAlert, IconMap, IconSuppression, IconMetrics,
} from "./icons";

const NAV = [
<<<<<<< HEAD
  { to: "/dashboard/live-feed", label: "Live Feed", Icon: IconFeed },
  { to: "/dashboard/zone-editor", label: "Zone Editor", Icon: IconZone },
  { to: "/dashboard/sensitivity", label: "Sensitivity", Icon: IconSliders },
  { to: "/dashboard/timeline", label: "Tamper Timeline", Icon: IconTimeline },
  { to: "/dashboard/alerts", label: "Alert Log", Icon: IconAlert },
  { to: "/dashboard/node-map", label: "Node Map", Icon: IconMap },
  { to: "/dashboard/suppression", label: "Suppression Stats", Icon: IconSuppression },
  { to: "/dashboard/metrics", label: "Metrics", Icon: IconMetrics },
=======
  { to: "/live-feed", label: "Live Feed", Icon: IconFeed },
  { to: "/zone-editor", label: "Zone Editor", Icon: IconZone },
  { to: "/sensitivity", label: "Sensitivity", Icon: IconSliders },
  { to: "/timeline", label: "Tamper Timeline", Icon: IconTimeline },
  { to: "/alerts", label: "Alert Log", Icon: IconAlert },
  { to: "/node-map", label: "Node Map", Icon: IconMap },
  { to: "/suppression", label: "Suppression Stats", Icon: IconSuppression },
  { to: "/metrics", label: "Metrics", Icon: IconMetrics },
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
];

export default function Sidebar() {
  return (
    <nav
      style={{
        width: "var(--sidebar-width)",
        flexShrink: 0,
        borderRight: "1px solid var(--border-hairline)",
        display: "flex",
        flexDirection: "column",
        padding: "var(--space-3)",
        gap: 2,
      }}
    >
      {NAV.map(({ to, label, Icon }) => (
        <NavLink
          key={to}
          to={to}
<<<<<<< HEAD
          className={({ isActive }) => `sidebar-link ${isActive ? 'active' : ''}`}
          style={({ isActive }) => ({
            display: "flex",
            alignItems: "center",
            gap: "12px",
            padding: "10px 12px",
            borderRadius: "6px",
=======
          style={({ isActive }) => ({
            display: "flex",
            alignItems: "center",
            gap: "var(--space-3)",
            padding: "10px var(--space-3)",
            borderRadius: "var(--radius-sm)",
>>>>>>> ba52db59a9e373c8edb5144296e6009ce3343566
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

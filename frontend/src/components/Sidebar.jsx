import { useLocation, useNavigate } from "react-router-dom";
import LineSidebar from "./LineSidebar";

const NAV = [
  { to: "/dashboard/live-feed", label: "Live Feed" },
  { to: "/dashboard/zone-editor", label: "Zone Editor" },
  { to: "/dashboard/sensitivity", label: "Sensitivity" },
  { to: "/dashboard/timeline", label: "Tamper Timeline" },
  { to: "/dashboard/alerts", label: "Alert Log" },
  { to: "/dashboard/node-map", label: "Node Map" },
  { to: "/dashboard/suppression", label: "Suppression Stats" },
  { to: "/dashboard/metrics", label: "Metrics" },
];

export default function Sidebar() {
  const location = useLocation();
  const navigate = useNavigate();

  const activeIndex = NAV.findIndex(item => location.pathname === item.to);

  const handleItemClick = (index) => {
    if (NAV[index]) {
      navigate(NAV[index].to);
    }
  };

  return (
    <aside
      style={{
        width: "var(--sidebar-width)",
        flexShrink: 0,
        borderRight: "1px solid var(--border-hairline)",
        display: "flex",
        flexDirection: "column",
        padding: "var(--space-4) 0",
        background: "var(--bg-void)",
        minHeight: "100%",
        boxSizing: "border-box",
        overflowX: "hidden"
      }}
    >
      <div
        style={{
          fontSize: "11px",
          fontFamily: "var(--font-mono)",
          color: "var(--ink-faint)",
          textTransform: "uppercase",
          letterSpacing: "1.2px",
          marginBottom: "16px",
          paddingLeft: "42px",
          fontWeight: 600
        }}
      >
        COMMAND NODES
      </div>

      <LineSidebar
        items={NAV.map(n => n.label)}
        accentColor="#f59e0b"
        textColor="#7a8496"
        markerColor="#2a3240"
        showIndex
        showMarker
        proximityRadius={100}
        maxShift={24}
        falloff="smooth"
        markerLength={36}
        markerGap={6}
        tickScale={0.5}
        scaleTick
        itemGap={18}
        fontSize={0.9}
        smoothing={100}
        defaultActive={activeIndex >= 0 ? activeIndex : 0}
        onItemClick={(index) => handleItemClick(index)}
      />
    </aside>
  );
}


import { useState, useEffect } from "react";
import { BrowserRouter, Routes, Route, Navigate, Outlet } from "react-router-dom";
import Sidebar from "./components/Sidebar";
import TopStatusBar from "./components/TopStatusBar";

import LandingPage from "./pages/LandingPage";
import LiveFeed from "./pages/LiveFeed";
import ZoneEditor from "./pages/ZoneEditor";
import SensitivitySliders from "./pages/SensitivitySliders";
import TamperTimeline from "./pages/TamperTimeline";
import AlertLog from "./pages/AlertLog";
import NodeMap from "./pages/NodeMap";
import SuppressionStats from "./pages/SuppressionStats";
import MetricsPanel from "./pages/MetricsPanel";

import { api } from "./api";

import DashboardBackground3D from "./components/DashboardBackground3D";

function DashboardLayout() {
  return (
    <div style={{ position: 'relative', height: '100%', width: '100%' }}>
      {/* 3D canvas — z-index 0, fills screen */}
      <DashboardBackground3D />

      {/* UI sits above the canvas — z-index 1 */}
      <div style={{ position: 'relative', zIndex: 1, height: '100%' }}>
        <div className="app-grid" style={{ backgroundColor: 'transparent' }}>
          <div className="app-topbar">
            <TopStatusBar />
          </div>
          <div className="app-sidebar" style={{ display: 'flex', flexDirection: 'column' }}>
            <Sidebar />
          </div>
          <main
            className="app-main"
            style={{
              padding: 'var(--space-6) var(--space-7)',
              background: 'rgba(5, 8, 16, 0.55)',
              backdropFilter: 'blur(14px)',
              WebkitBackdropFilter: 'blur(14px)',
              borderLeft: '1px solid rgba(0, 220, 180, 0.12)',
              display: 'flex',
              justifyContent: 'center',
            }}
          >
            <div style={{ width: '100%', maxWidth: 1080 }}>
              <Outlet />
            </div>
          </main>
        </div>
      </div>
    </div>
  );
}

export default function App() {
  const [isInitializing, setIsInitializing] = useState(true);

  useEffect(() => {
    api.getNodes()
      .catch(() => {})
      .finally(() => {
        setIsInitializing(false);
      });
  }, []);

  if (isInitializing) {
    return (
      <div style={{ display: "flex", alignItems: "center", justifyContent: "center", height: "100vh", background: "var(--bg-void)", color: "var(--ink-muted)", fontFamily: "var(--font-mono)" }}>
        <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: "16px" }}>
          <div className="pulse-dot" style={{ width: 24, height: 24, borderRadius: 12, background: "var(--signal-amber)" }}></div>
          <div>INITIALIZING T.R.A.C.E.D...</div>
        </div>
      </div>
    );
  }

  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<LandingPage />} />
        <Route path="/dashboard" element={<DashboardLayout />}>
          <Route index element={<Navigate to="live-feed" replace />} />
          <Route path="live-feed" element={<LiveFeed />} />
          <Route path="zone-editor" element={<ZoneEditor />} />
          <Route path="sensitivity" element={<SensitivitySliders />} />
          <Route path="timeline" element={<TamperTimeline />} />
          <Route path="alerts" element={<AlertLog />} />
          <Route path="node-map" element={<NodeMap />} />
          <Route path="suppression" element={<SuppressionStats />} />
          <Route path="metrics" element={<MetricsPanel />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter>
  );
}

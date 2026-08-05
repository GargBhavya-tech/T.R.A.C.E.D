import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import Sidebar from "./components/Sidebar";
import TopStatusBar from "./components/TopStatusBar";

import LiveFeed from "./pages/LiveFeed";
import ZoneEditor from "./pages/ZoneEditor";
import SensitivitySliders from "./pages/SensitivitySliders";
import TamperTimeline from "./pages/TamperTimeline";
import AlertLog from "./pages/AlertLog";
import NodeMap from "./pages/NodeMap";
import SuppressionStats from "./pages/SuppressionStats";
import MetricsPanel from "./pages/MetricsPanel";

export default function App() {
  return (
    <BrowserRouter>
      <div style={{ display: "flex", flexDirection: "column", height: "100%" }}>
        <TopStatusBar />
        <div style={{ display: "flex", flex: 1, minHeight: 0 }}>
          <Sidebar />
          <main
            style={{
              flex: 1,
              overflowY: "auto",
              padding: "var(--space-5)",
            }}
          >
            <Routes>
              <Route path="/" element={<Navigate to="/live-feed" replace />} />
              <Route path="/live-feed" element={<LiveFeed />} />
              <Route path="/zone-editor" element={<ZoneEditor />} />
              <Route path="/sensitivity" element={<SensitivitySliders />} />
              <Route path="/timeline" element={<TamperTimeline />} />
              <Route path="/alerts" element={<AlertLog />} />
              <Route path="/node-map" element={<NodeMap />} />
              <Route path="/suppression" element={<SuppressionStats />} />
              <Route path="/metrics" element={<MetricsPanel />} />
            </Routes>
          </main>
        </div>
      </div>
    </BrowserRouter>
  );
}

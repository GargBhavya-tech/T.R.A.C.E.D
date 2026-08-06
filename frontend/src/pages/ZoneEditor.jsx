import { useEffect, useRef, useState } from "react";
import Panel from "../components/Panel";
import EmptyState from "../components/EmptyState";
import NodePicker from "../components/NodePicker";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api";

export default function ZoneEditor() {
  const { data: nodes } = usePolling(() => api.getNodes(), 3000);
  const [selected, setSelected] = useState(null);
  const [zones, setZones] = useState([]);
  const [drawing, setDrawing] = useState([]);
  const [status, setStatus] = useState(null);
  const imgRef = useRef(null);

  useEffect(() => {
    if (!selected && nodes?.length) {
      const firstOnline = nodes.find((n) => n.online) || nodes[0];
      setSelected(firstOnline.node_id);
    }
  }, [nodes, selected]);

  useEffect(() => {
    if (!selected) return;
    api.getZones(selected).then((zs) => setZones(zs.zones || []));
    setDrawing([]);
  }, [selected]);

  function handleClick(e) {
    const rect = imgRef.current.getBoundingClientRect();
    const scaleX = imgRef.current.naturalWidth / rect.width || 1;
    const scaleY = imgRef.current.naturalHeight / rect.height || 1;
    const x = (e.clientX - rect.left) * scaleX;
    const y = (e.clientY - rect.top) * scaleY;
    setDrawing((prev) => [...prev, [Math.round(x), Math.round(y)]]);
  }

  function finishZone() {
    if (drawing.length < 3) {
      setStatus("Need at least 3 points to close a zone.");
      return;
    }
    setZones((prev) => [
      ...prev,
      { zone_id: `zone_${Date.now()}`, points: drawing, label: "" },
    ]);
    setDrawing([]);
    setStatus(null);
  }

  function removeZone(zoneId) {
    setZones((prev) => prev.filter((z) => z.zone_id !== zoneId));
  }

  async function save() {
    setStatus("Saving…");
    try {
      await api.putZones(selected, { zones });
      setStatus("Saved — the running pipeline reloaded this node's mask.");
    } catch (e) {
      setStatus(`Save failed: ${e.message}`);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <Panel eyebrow="Ticket #49" title="Zone Editor">
        <NodePicker nodes={nodes} selected={selected} onSelect={setSelected} />
      </Panel>

      <div style={{ display: "flex", gap: "var(--space-4)", alignItems: "flex-start" }}>
        <Panel title="Draw an ignore zone" style={{ flex: 1 }}>
          {!selected && <EmptyState>Select a node above.</EmptyState>}
          {selected && (
            <>
              <div
                style={{
                  position: "relative",
                  maxWidth: 640,
                  border: "1px solid var(--border-hairline)",
                  borderRadius: "var(--radius-sm)",
                  cursor: "crosshair",
                  lineHeight: 0,
                }}
                onClick={handleClick}
              >
                <img
                  ref={imgRef}
                  src={api.liveFrameUrl(selected)}
                  alt={`${selected} frame`}
                  style={{ width: "100%", display: "block" }}
                  onError={(e) => {
                    e.target.style.display = "none";
                  }}
                />
                <svg
                  style={{ position: "absolute", inset: 0, width: "100%", height: "100%", pointerEvents: "none" }}
                  viewBox={`0 0 ${imgRef.current?.naturalWidth || 640} ${imgRef.current?.naturalHeight || 480}`}
                >
                  {zones.map((z) => (
                    <polygon
                      key={z.zone_id}
                      points={z.points.map((p) => p.join(",")).join(" ")}
                      fill="rgba(232,163,61,0.18)"
                      stroke="var(--signal-amber)"
                      strokeWidth="2"
                    />
                  ))}
                  {drawing.length > 0 && (
                    <polyline
                      points={drawing.map((p) => p.join(",")).join(" ")}
                      fill="none"
                      stroke="var(--tier-normal)"
                      strokeWidth="2"
                      strokeDasharray="4 3"
                    />
                  )}
                  {drawing.map(([x, y], i) => (
                    <circle key={i} cx={x} cy={y} r="4" fill="var(--tier-normal)" />
                  ))}
                </svg>
              </div>
              <div style={{ display: "flex", gap: "var(--space-2)", marginTop: "var(--space-3)" }}>
                <ActionButton onClick={finishZone} disabled={drawing.length < 3}>
                  Close polygon ({drawing.length} pts)
                </ActionButton>
                <ActionButton onClick={() => setDrawing([])} disabled={drawing.length === 0} secondary>
                  Cancel draw
                </ActionButton>
                <ActionButton onClick={save}>Save zones</ActionButton>
              </div>
              {status && (
                <p style={{ fontSize: 12, color: "var(--ink-muted)", marginTop: "var(--space-2)" }}>{status}</p>
              )}
              <p style={{ fontSize: 11.5, color: "var(--ink-faint)", marginTop: "var(--space-2)" }}>
                Click on the frame to add points. Points use the frame's native pixel
                coordinates, same space as the actual foreground mask (#12).
              </p>
            </>
          )}
        </Panel>

        <Panel title={`Zones on ${selected || "—"}`} style={{ width: 260, flexShrink: 0 }}>
          {zones.length === 0 && <EmptyState>No zones defined.</EmptyState>}
          {zones.map((z) => (
            <div
              key={z.zone_id}
              style={{
                display: "flex", justifyContent: "space-between", alignItems: "center",
                padding: "var(--space-2)", borderBottom: "1px solid var(--border-hairline)",
                fontSize: 12.5,
              }}
            >
              <span className="mono">{z.zone_id.replace("zone_", "z")}</span>
              <button
                onClick={() => removeZone(z.zone_id)}
                style={{ background: "none", border: "none", color: "var(--tier-critical)", fontSize: 12 }}
              >
                remove
              </button>
            </div>
          ))}
        </Panel>
      </div>
    </div>
  );
}

function ActionButton({ children, onClick, disabled, secondary }) {
  return (
    <button
      onClick={onClick}
      disabled={disabled}
      style={{
        padding: "8px 14px",
        borderRadius: "var(--radius-sm)",
        border: secondary ? "1px solid var(--border-hairline)" : "none",
        background: disabled ? "var(--bg-panel-raised)" : secondary ? "transparent" : "var(--signal-amber)",
        color: disabled ? "var(--ink-faint)" : secondary ? "var(--ink-primary)" : "var(--bg-void)",
        fontWeight: 600,
        fontSize: 12.5,
        opacity: disabled ? 0.5 : 1,
      }}
    >
      {children}
    </button>
  );
}

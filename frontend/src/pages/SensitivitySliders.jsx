import { useEffect, useState } from "react";
import Panel from "../components/Panel";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api";

const FIELDS = [
  {
    key: "edr_threshold",
    label: "EDR threshold (occlusion)",
    help: "Below this, Sobel edge-density reads as a covered lens.",
    min: 0, max: 1, step: 0.005,
  },
  {
    key: "laplacian_threshold",
    label: "Laplacian threshold (defocus)",
    help: "Below this, Laplacian variance reads as a defocused camera.",
    min: 0, max: 15000, step: 10,
  },
  {
    key: "histogram_confirm_threshold",
    label: "Histogram confirm threshold",
    help: "Below this intersection, histogram BOOSTS confidence on top of an already-triggered primary signal — it never triggers alone (#18).",
    min: 0, max: 1, step: 0.005,
  },
  {
    key: "darkness_threshold",
    label: "🌙 Darkness threshold (Zero-DCE++ gate)",
    help: "Frames with mean luminance below this fraction trigger Zero-DCE++ low-light enhancement at Layer 0 (Bible v6 §3.1). Default ≈ 0.118 (30/255). Set to 0 to disable.",
    min: 0, max: 0.5, step: 0.005,
  },
];

export default function SensitivitySliders() {
  const { data: remote } = usePolling(() => api.getSensitivity(), 4000);
  const [local, setLocal] = useState(null);
  const [status, setStatus] = useState(null);

  useEffect(() => {
    if (remote && !local) setLocal(remote);
  }, [remote, local]);

  async function apply(key, value) {
    setLocal((prev) => ({ ...prev, [key]: value }));
  }

  async function save() {
    setStatus("Applying…");
    try {
      await api.putSensitivity(local);
      setStatus("Applied — every running node picks this up on its very next frame, no restart (#19).");
    } catch (e) {
      setStatus(`Failed: ${e.message}`);
    }
  }

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <Panel eyebrow="Bible v6" title="Sensitivity">
        <p style={{ fontSize: 12.5, color: "var(--ink-muted)", margin: 0 }}>
          Current defaults were tuned against a synthetic demo dataset, not real UHCTD
          footage — see <code className="mono">docs/ticket_14_16_tuning_status.md</code>.
          The Darkness Threshold controls the Zero-DCE++ low-light gate (Bible v6 §3.1).
        </p>
      </Panel>

      <Panel title="Thresholds">
        {!local && <p style={{ color: "var(--ink-muted)" }}>Loading current config…</p>}
        {local && (
          <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-5)" }}>
            {FIELDS.map((f) => (
              <div key={f.key}>
                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 4 }}>
                  <label style={{ fontSize: 13, fontWeight: 500 }}>{f.label}</label>
                  <span className="mono" style={{ fontSize: 13, color: "var(--signal-amber)" }}>
                    {Number(local[f.key] ?? 0).toFixed(f.max <= 1 ? 4 : 2)}
                  </span>
                </div>
                <input
                  type="range"
                  min={f.min}
                  max={f.max}
                  step={f.step}
                  value={local[f.key] ?? f.min}
                  onChange={(e) => apply(f.key, parseFloat(e.target.value))}
                  style={{ width: "100%", accentColor: "var(--signal-amber)" }}
                />
                <p style={{ fontSize: 11.5, color: "var(--ink-faint)", margin: "4px 0 0" }}>{f.help}</p>
              </div>
            ))}

            <div>
              <button
                onClick={save}
                style={{
                  padding: "8px 16px", borderRadius: "var(--radius-sm)", border: "none",
                  background: "var(--signal-amber)", color: "var(--bg-void)", fontWeight: 600, fontSize: 12.5,
                }}
              >
                Apply live
              </button>
              {status && (
                <p style={{ fontSize: 12, color: "var(--ink-muted)", marginTop: "var(--space-2)" }}>{status}</p>
              )}
            </div>
          </div>
        )}
      </Panel>
    </div>
  );
}

import Panel from "../components/Panel";
import EmptyState from "../components/EmptyState";
import { usePolling } from "../hooks/usePolling";
import { api } from "../api";

function Bar({ value, color }) {
  return (
    <div style={{ background: "var(--bg-panel-raised)", borderRadius: 4, height: 8, overflow: "hidden" }}>
      <div style={{ width: `${Math.min(value * 100, 100)}%`, height: "100%", background: color, transition: "width 0.3s" }} />
    </div>
  );
}

export default function SuppressionStats() {
  const { data: counters } = usePolling(() => api.getSuppressionCounters(), 2000);
  const { data: zoneStats } = usePolling(() => api.getSuppressionStats(), 2000);

  const counterEntries = Object.entries(counters || {});
  const zoneEntries = Object.entries(zoneStats || {});

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
      <Panel eyebrow="Ticket #54" title="Suppression Stats">
        <p style={{ fontSize: 12.5, color: "var(--ink-muted)", margin: 0 }}>
          Counts of signals suppressed by debounce (#20) and by the histogram-confirming
          guard (#18) — "how many false alarms we didn't send." Debounce counts real
          CANDIDATE→NORMAL "(flicker)" transitions. The histogram-guard count is a judgment
          call, documented in <code className="mono">backend/pipeline.py</code>: histogram
          never actually suppresses a primary trigger (per #18, it only ever adds confidence
          on top of one) — so this counts frames where the histogram signal shifted enough
          that it would have looked alarming, but no primary signal was present for it to
          confirm, so nothing fired.
        </p>
      </Panel>

      <Panel title="Per-node suppression counts">
        {counterEntries.length === 0 && <EmptyState>No frames processed yet.</EmptyState>}
        {counterEntries.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-4)" }}>
            {counterEntries.map(([nodeId, c]) => (
              <div key={nodeId} style={{ display: "grid", gridTemplateColumns: "140px 1fr 1fr", gap: "var(--space-4)", alignItems: "center" }}>
                <span className="mono" style={{ fontSize: 13 }}>{nodeId}</span>
                <div>
                  <div style={{ fontSize: 11, color: "var(--ink-muted)" }}>Debounce-suppressed (flicker)</div>
                  <div className="mono" style={{ fontSize: 20, color: "var(--signal-amber)" }}>{c.debounce_suppressed_count}</div>
                </div>
                <div>
                  <div style={{ fontSize: 11, color: "var(--ink-muted)" }}>Histogram-guard-suppressed</div>
                  <div className="mono" style={{ fontSize: 20, color: "var(--signal-amber)" }}>{c.histogram_guard_suppressed_count}</div>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>

      <Panel eyebrow="New, on top of #12 — not one of the original 46 tickets" title="Zone Suppression">
        <p style={{ fontSize: 12.5, color: "var(--ink-muted)", margin: "0 0 var(--space-3) 0" }}>
          A different, also-real statistic: what fraction of each frame ignore-zones are
          excluding from detection math, derived from #12's real{" "}
          <code className="mono">ZonedBackgroundModel</code> output.
        </p>
        {zoneEntries.length === 0 && <EmptyState>No frames processed yet.</EmptyState>}
        {zoneEntries.length > 0 && (
          <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-5)" }}>
            {zoneEntries.map(([nodeId, s]) => (
              <div key={nodeId}>
                <div style={{ display: "flex", justifyContent: "space-between", marginBottom: 6 }}>
                  <span className="mono" style={{ fontSize: 13 }}>{nodeId}</span>
                  <span className="mono" style={{ fontSize: 11.5, color: "var(--ink-faint)" }}>
                    {s.frames_processed} frames processed
                  </span>
                </div>
                <div style={{ marginBottom: 10 }}>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5, marginBottom: 3 }}>
                    <span style={{ color: "var(--ink-muted)" }}>Zone-suppressed pixels</span>
                    <span className="mono">{(s.ignored_ratio_ema * 100).toFixed(2)}%</span>
                  </div>
                  <Bar value={s.ignored_ratio_ema} color="var(--signal-amber)" />
                </div>
                <div>
                  <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11.5, marginBottom: 3 }}>
                    <span style={{ color: "var(--ink-muted)" }}>Foreground ratio (non-ignored area)</span>
                    <span className="mono">{(s.foreground_ratio_ema * 100).toFixed(2)}%</span>
                  </div>
                  <Bar value={s.foreground_ratio_ema} color="var(--tier-normal)" />
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}

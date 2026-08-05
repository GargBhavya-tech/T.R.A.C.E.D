const WIDTH = 640;
const HEIGHT = 200;
const PAD = 28;

function pathFor(points, xOf, yOf, accessor) {
  const valid = points.filter((p) => accessor(p) !== null && accessor(p) !== undefined);
  if (valid.length < 2) return "";
  return valid.map((p, i) => `${i === 0 ? "M" : "L"} ${xOf(p.t)} ${yOf(accessor(p))}`).join(" ");
}

// Laplacian variance has a huge, scene-dependent dynamic range (0 to
// tens of thousands) — normalized against the series' own max so it's
// visually comparable to the two already-bounded [0,1] signals. This is
// a display-only transform; the raw values are still what's plotted for
// EDR/histogram and what tooltips would show.
function laplacianNorm(points) {
  const max = Math.max(1, ...points.map((p) => p.laplacian_variance || 0));
  return (p) => (p.laplacian_variance == null ? null : p.laplacian_variance / max);
}

export default function SignalChart({ points, eventMarkers = [] }) {
  if (!points || points.length < 2) return null;

  const tMin = points[0].t;
  const tMax = points[points.length - 1].t;
  const xOf = (t) => PAD + ((t - tMin) / Math.max(tMax - tMin, 0.001)) * (WIDTH - PAD * 2);
  const yOf = (v) => HEIGHT - PAD - v * (HEIGHT - PAD * 2);

  const lapAccessor = laplacianNorm(points);

  return (
    <svg viewBox={`0 0 ${WIDTH} ${HEIGHT}`} style={{ width: "100%", height: "auto" }}>
      {/* gridlines */}
      {[0, 0.25, 0.5, 0.75, 1].map((v) => (
        <line key={v} x1={PAD} x2={WIDTH - PAD} y1={yOf(v)} y2={yOf(v)} stroke="var(--border-hairline)" strokeWidth="1" />
      ))}

      {/* confirmed-event markers */}
      {eventMarkers.map((m, i) => (
        <line
          key={i}
          x1={xOf(m.t)} x2={xOf(m.t)} y1={PAD} y2={HEIGHT - PAD}
          stroke={m.tier === "critical" ? "var(--tier-critical)" : "var(--tier-warning)"}
          strokeWidth="1.5"
          strokeDasharray="3 3"
        />
      ))}

      <path d={pathFor(points, xOf, yOf, (p) => p.edr)} fill="none" stroke="var(--signal-amber)" strokeWidth="1.75" />
      <path d={pathFor(points, xOf, yOf, lapAccessor)} fill="none" stroke="var(--tier-normal)" strokeWidth="1.75" />
      <path
        d={pathFor(points, xOf, yOf, (p) => p.histogram_intersection)}
        fill="none"
        stroke="var(--ink-muted)"
        strokeWidth="1.25"
        strokeDasharray="2 2"
      />
    </svg>
  );
}

export function SignalChartLegend() {
  const item = (color, label, dashed) => (
    <span style={{ display: "flex", alignItems: "center", gap: 5, fontSize: 11, color: "var(--ink-muted)" }}>
      <span style={{ width: 14, height: 2, background: color, opacity: dashed ? 0.7 : 1 }} />
      {label}
    </span>
  );
  return (
    <div style={{ display: "flex", gap: "var(--space-4)", marginTop: 6 }}>
      {item("var(--signal-amber)", "EDR")}
      {item("var(--tier-normal)", "Laplacian (normalized)")}
      {item("var(--ink-muted)", "Histogram intersection")}
    </div>
  );
}

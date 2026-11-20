"use client";
// A small single-series chart (step 51): a line for rates (narrow range, so the axis need not start at
// zero) or bars for amounts (always from zero). Hovering or focusing a point shows its value; the
// numbers are also in a table next to it, so nothing depends on seeing the chart.
import { useState } from "react";

type Point = { label: string; value: number | null };

export function MiniChart({ points, kind, unit, label, min }: { points: Point[]; kind: "line" | "bar"; unit: string; label: string; min?: number }) {
  const [hover, setHover] = useState<number | null>(null);
  const W = 520, H = 150, PAD = { l: 36, r: 8, t: 10, b: 22 };
  const values = points.map((p) => p.value ?? 0);
  const lo = kind === "bar" ? 0 : Math.min(min ?? Infinity, ...values) - 1;
  const hi = Math.max(...values, lo + 1);
  const x = (i: number) => PAD.l + ((W - PAD.l - PAD.r) * (i + 0.5)) / points.length;
  const y = (v: number) => PAD.t + (H - PAD.t - PAD.b) * (1 - (v - lo) / (hi - lo));
  const step = (W - PAD.l - PAD.r) / points.length;
  const shown = hover !== null ? points[hover] : points[points.length - 1];
  const fmt = (v: number | null) => (v === null ? "—" : `${v.toLocaleString()}${unit}`);
  return (
    <figure className="minichart" aria-label={label}>
      <div className="small" aria-live="polite"><b>{shown?.label}</b>: {fmt(shown?.value ?? null)}</div>
      <svg viewBox={`0 0 ${W} ${H}`} role="group" aria-label={label}>
        {[lo, (lo + hi) / 2, hi].map((v) => (
          <g key={v}>
            <line x1={PAD.l} x2={W - PAD.r} y1={y(v)} y2={y(v)} className="grid" />
            <text x={PAD.l - 4} y={y(v) + 3} textAnchor="end" className="axis">{kind === "line" ? v.toFixed(1) : Math.round(v).toLocaleString()}</text>
          </g>
        ))}
        {kind === "line" && (
          <polyline className="series-line" fill="none" points={points.map((p, i) => `${x(i)},${y(p.value ?? lo)}`).join(" ")} />
        )}
        {points.map((p, i) => (
          <g key={p.label} role="img" onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)} tabIndex={0} onFocus={() => setHover(i)} onBlur={() => setHover(null)}
            aria-label={`${p.label}: ${fmt(p.value)}`}>
            <rect x={x(i) - step / 2} y={PAD.t} width={step} height={H - PAD.t - PAD.b} fill="transparent" />
            {kind === "bar" ? (
              <path className={`series-bar ${hover === i ? "on" : ""}`}
                d={barPath(x(i) - step / 2 + 1, y(p.value ?? 0), step - 2, y(0) - y(p.value ?? 0))} />
            ) : (
              <circle className={`series-dot ${hover === i ? "on" : ""}`} cx={x(i)} cy={y(p.value ?? lo)} r={hover === i ? 5 : 4} />
            )}
            {(i === 0 || i === points.length - 1 || i % 3 === 0) && <text x={x(i)} y={H - 6} textAnchor="middle" className="axis">{p.label.slice(2)}</text>}
          </g>
        ))}
      </svg>
    </figure>
  );
}

/** A bar with 4 px rounded top corners, anchored to the baseline. */
function barPath(x: number, top: number, w: number, h: number): string {
  if (h <= 0) return "";
  const r = Math.min(4, w / 2, h);
  return `M${x},${top + h} V${top + r} Q${x},${top} ${x + r},${top} H${x + w - r} Q${x + w},${top} ${x + w},${top + r} V${top + h} Z`;
}

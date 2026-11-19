"use client";
// 3x3 risk matrix: patient impact (rows) x supply chain risk (columns). Click a cell to filter.
import { Info } from "./Info";

const LEVELS = ["HIGH", "MEDIUM", "LOW"] as const;
// Final class for each pair (EMA matrix M), used to colour the cells.
const FINAL: Record<string, string> = {
  "HIGH-HIGH": "HIGH", "HIGH-MEDIUM": "HIGH", "HIGH-LOW": "MEDIUM",
  "MEDIUM-HIGH": "HIGH", "MEDIUM-MEDIUM": "MEDIUM", "MEDIUM-LOW": "MEDIUM",
  "LOW-HIGH": "MEDIUM", "LOW-MEDIUM": "MEDIUM", "LOW-LOW": "LOW",
};

export function RiskMatrix({
  grid,
  selected,
  onSelect,
}: {
  grid: Record<string, Record<string, string[]>>;
  selected: string | null;
  onSelect: (cell: string | null, groups: string[]) => void;
}) {
  return (
    <div className="matrix" role="group" aria-label="Risk matrix: patient impact by supply chain risk">
      <div className="matrix-corner small muted">Patient impact ↓ · Supply risk →<Info k="risk_matrix" /></div>
      {LEVELS.map((sc) => <div key={sc} className="matrix-head">{sc}</div>)}
      {LEVELS.map((pi) => [
        <div key={`h-${pi}`} className="matrix-head">{pi}</div>,
        ...LEVELS.map((sc) => {
          const key = `${pi}-${sc}`;
          const groups = grid[pi]?.[sc] ?? [];
          return (
            <button
              key={key}
              className={`matrix-cell badge ${FINAL[key]} ${selected === key ? "selected" : ""}`}
              onClick={() => onSelect(selected === key ? null : key, groups)}
              aria-pressed={selected === key}
              title={groups.join(", ") || "none"}
            >
              <span className="matrix-count">{groups.length}</span>
              <span className="small">{groups.join(" ")}</span>
            </button>
          );
        }),
      ])}
    </div>
  );
}

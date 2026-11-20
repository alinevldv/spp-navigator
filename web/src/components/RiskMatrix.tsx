"use client";
// 3x3 risk matrix: patient impact (rows) x supply chain risk (columns), as a heat map. Each cell shows
// only how many product groups are in it, shaded by that number and coloured by the final class it
// gives (EMA matrix M), so it stays readable with 20 or 2,000 products. Click a cell to filter.
const LEVELS = ["HIGH", "MEDIUM", "LOW"] as const;
// Final class for each pair (EMA matrix M), used to colour the cells.
const FINAL: Record<string, string> = {
  "HIGH-HIGH": "HIGH", "HIGH-MEDIUM": "HIGH", "HIGH-LOW": "MEDIUM",
  "MEDIUM-HIGH": "HIGH", "MEDIUM-MEDIUM": "MEDIUM", "MEDIUM-LOW": "MEDIUM",
  "LOW-HIGH": "MEDIUM", "LOW-MEDIUM": "MEDIUM", "LOW-LOW": "LOW",
};
const SHORT: Record<string, string> = { HIGH: "High", MEDIUM: "Med", LOW: "Low" };

export function RiskMatrix({
  grid,
  selected,
  onSelect,
}: {
  grid: Record<string, Record<string, string[]>>;
  selected: string | null;
  onSelect: (cell: string | null, groups: string[]) => void;
}) {
  const counts = LEVELS.flatMap((pi) => LEVELS.map((sc) => grid[pi]?.[sc]?.length ?? 0));
  const max = Math.max(1, ...counts);
  return (
    <div className="heat" role="group" aria-label="Risk matrix: patient impact by supply chain risk">
      <div className="heat-axis-y small muted" aria-hidden="true">Patient impact</div>
      <div className="heat-grid">
        <span />
        {LEVELS.map((sc) => <span key={sc} className="heat-head small muted">{SHORT[sc]}</span>)}
        {LEVELS.map((pi) => [
          <span key={`h-${pi}`} className="heat-head small muted">{SHORT[pi]}</span>,
          ...LEVELS.map((sc) => {
            const key = `${pi}-${sc}`;
            const groups = grid[pi]?.[sc] ?? [];
            // At least a faint tint, so the final-class colour shows even for one product.
            const strength = groups.length ? 25 + Math.round((75 * groups.length) / max) : 0;
            return (
              <button
                key={key}
                className={`heat-cell ${FINAL[key]} ${selected === key ? "selected" : ""} ${groups.length ? "" : "empty"}`}
                style={{ ["--strength" as string]: `${strength}%` }}
                onClick={() => onSelect(selected === key ? null : key, groups)}
                aria-pressed={selected === key}
                disabled={groups.length === 0}
                aria-label={`Patient impact ${pi}, supply risk ${sc}: ${groups.length} product group(s), final class ${FINAL[key]}`}
              >
                {groups.length || "·"}
              </button>
            );
          }),
        ])}
      </div>
      <div className="heat-axis-x small muted" aria-hidden="true">Supply chain risk</div>
    </div>
  );
}

"use client";
import type { ReactNode } from "react";
import { Info } from "./Info";

export function Badge({ level }: { level?: string | null }) {
  if (!level) return null;
  const cls = level === "OUT OF SCOPE" ? "OUT" : level;
  return <span className={`badge ${cls}`}>{level}</span>;
}

export function Tile({ label, value, info }: { label: string; value: ReactNode; info?: string }) {
  return (
    <div className="tile">
      <div className="label">{label}{info && <Info k={info} />}</div>
      <div className="value">{value}</div>
    </div>
  );
}

export function Loading({ error, loading }: { error: string | null; loading: boolean }) {
  if (error) return <div className="alert error">Could not load: {error}. Is the API running?</div>;
  if (loading) return <p className="muted">Loading…</p>;
  return null;
}

export function Tabs<T extends string>({ tabs, value, onChange }: { tabs: T[]; value: T; onChange: (t: T) => void }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map((t) => (
        <button key={t} role="tab" aria-selected={t === value} className={t === value ? "on" : ""} onClick={() => onChange(t)}>
          {t}
        </button>
      ))}
    </div>
  );
}

/** A simple table from rows of plain values. */
export function DataTable({
  rows,
  columns,
  info = {},
  fill = false,
}: {
  rows: Record<string, unknown>[];
  columns?: string[];
  info?: Record<string, string>; // column title -> explanation key
  fill?: boolean; // take the remaining height and scroll inside (one-screen pages, step 25)
}) {
  if (!rows.length) return <p className="muted">Nothing to show.</p>;
  const cols = columns ?? Object.keys(rows[0]);
  return (
    <div className={`table-wrap${fill ? " fill" : ""}`} tabIndex={0} role="region" aria-label="Table">
      <table>
        <thead>
          <tr>{cols.map((c) => <th key={c}>{c}{info[c] && <Info k={info[c]} />}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{cols.map((c) => <td key={c}>{show(r[c])}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function show(v: unknown): string {
  if (v === null || v === undefined) return "";
  if (typeof v === "boolean") return v ? "yes" : "no";
  if (typeof v === "number") return Number.isInteger(v) ? String(v) : v.toFixed(1);
  if (Array.isArray(v)) return v.map(show).join(", ");
  if (typeof v === "object") return JSON.stringify(v);
  return String(v);
}

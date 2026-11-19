"use client";
import { useEffect } from "react";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

/** Product group dropdown fed by the portfolio. */
export function GroupPicker({ value, onChange, inScopeOnly = false }: { value: string; onChange: (g: string) => void; inScopeOnly?: boolean }) {
  const { datasetId, asOf } = useSettings();
  const { data } = useApi(
    async () =>
      unwrap(await api.GET("/datasets/{dataset_id}/portfolio", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const rows = (data?.rows ?? []).filter((r) => !inScopeOnly || r.in_scope);
  // Another dataset has other group IDs: when the chosen one is not in it, switch to its first group.
  const missing = rows.length > 0 && !rows.some((r) => r.group === value);
  useEffect(() => {
    if (missing) onChange(rows[0].group);
  }, [missing]); // eslint-disable-line react-hooks/exhaustive-deps
  return (
    <select aria-label="Product group" value={value} onChange={(e) => onChange(e.target.value)} style={{ minWidth: 320 }}>
      {rows.length === 0 && <option value={value}>{value}</option>}
      {rows.map((r) => (
        <option key={r.group} value={r.group}>{r.group}  {r.inn} ({r.form})</option>
      ))}
    </select>
  );
}

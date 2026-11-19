"use client";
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
  return (
    <select aria-label="Product group" value={value} onChange={(e) => onChange(e.target.value)} style={{ minWidth: 320 }}>
      {rows.length === 0 && <option value={value}>{value}</option>}
      {rows.map((r) => (
        <option key={r.group} value={r.group}>{r.group}  {r.inn} ({r.form})</option>
      ))}
    </select>
  );
}

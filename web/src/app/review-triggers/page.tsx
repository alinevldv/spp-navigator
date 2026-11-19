"use client";
// Review triggers (R-G-7): which plans need updating after a change in the data.
import { useState } from "react";
import { Info } from "@/components/Info";
import { DataTable, Loading, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function ReviewTriggersPage() {
  const { datasetId, asOf } = useSettings();
  const [previous, setPrevious] = useState<number | "">("");
  const datasets = useApi(async () => unwrap(await api.GET("/datasets")), []);
  const r = useApi(
    async () =>
      unwrap(await api.GET("/datasets/{dataset_id}/review", {
        params: { path: { dataset_id: datasetId }, query: { as_of: asOf, ...(previous === "" ? {} : { previous_id: previous }) } },
      })),
    [datasetId, asOf, previous],
  );
  return (
    <>
      <h1>Review triggers<Info k="review_triggers" /></h1>
      <div className="row">
        <span className="muted">Compare this dataset with an older version and list the plans that need updating.</span>
        <label>Compare with<br />
          <select value={previous} onChange={(e) => setPrevious(e.target.value === "" ? "" : Number(e.target.value))}>
            <option value="">Demo changes (fictional)</option>
            {(datasets.data ?? []).filter((d) => d.id !== datasetId).map((d) => <option key={d.id} value={d.id}>Older version: {d.name}</option>)}
          </select>
        </label>
        {r.data && <Tile label="Plans to update" value={new Set(r.data.triggers.map((t) => t.group_id)).size} info="review_triggers" />}
      </div>
      <Loading error={r.error} loading={r.loading && !r.data} />
      {r.data && (r.data.triggers.length === 0 ? <div className="alert ok">No plan needs updating.</div> : (
        <DataTable fill rows={r.data.triggers.map((t) => ({ Group: t.group_id, Trigger: t.code, "What changed": t.message }))} />
      ))}
    </>
  );
}

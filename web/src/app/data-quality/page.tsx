"use client";
import { Info } from "@/components/Info";
import { DataTable, Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function DataQualityPage() {
  const { datasetId, asOf } = useSettings();
  const q = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/data-quality", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  return (
    <>
      <h1>Data quality</h1>
      <Loading error={q.error} loading={q.loading && !q.data} />
      {q.data && (
        <div className="cols" style={{ gridTemplateRows: "minmax(0, 1fr) minmax(0, 1fr)" }}>
          <div className="box">
            <h2>Problems found while loading<Info k="load_issues" /></h2>
            {q.data.load_issues.length ? <DataTable fill rows={q.data.load_issues.map((Problem) => ({ Problem }))} /> : <div className="alert ok">No loading problems.</div>}
          </div>
          <div className="box">
            <h2>Export blockers<Info k="export_blocked" /></h2>
            {q.data.export_blockers.length ? (
              <DataTable fill rows={q.data.export_blockers.map((b) => ({ Group: b.group, "Active substance": b.inn, "Final class": b.final_class, Missing: b.missing }))} />
            ) : <div className="alert ok">Every in-scope group is complete.</div>}
          </div>
          <div className="box">
            <h2>Data gaps with justification (R-G-8)<Info k="data_gaps" /></h2>
            <DataTable fill rows={q.data.data_gaps} />
          </div>
          <div className="box">
            <h2>Sign-off status<Info k="signoff" /> <span className="small muted" style={{ fontWeight: 400 }}>sections and owners are company policy</span></h2>
            <DataTable fill rows={q.data.signoffs} />
          </div>
        </div>
      )}
    </>
  );
}

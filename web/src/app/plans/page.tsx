"use client";
// Plans and reviews (step 21): the review calendar, every saved plan, and what changed between them.
import Link from "next/link";
import { useState } from "react";
import { DownloadLink } from "@/components/DownloadLink";
import { Info } from "@/components/Info";
import { Badge, DataTable, Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const STATUS_BADGE: Record<string, string> = {
  overdue: "HIGH", "changed since last plan": "HIGH", "no plan stored": "MEDIUM", "due soon": "MEDIUM", ok: "LOW",
};

export default function PlansPage() {
  const { datasetId, asOf } = useSettings();
  const cal = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/review-calendar", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const versions = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/plan-versions", { params: { path: { dataset_id: datasetId } } })),
    [datasetId],
  );
  return (
    <>
      <h1>Plans and reviews</h1>
      <div className="cols">
      <div className="box">
      <h2>Review calendar<Info k="review_calendar" /></h2>
      <Loading error={cal.error} loading={cal.loading && !cal.data} />
      {cal.data && (
        <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Review calendar">
          <table>
            <thead>
              <tr><th>Product</th><th>Final class</th><th>Status</th><th>Last plan</th><th>Next review</th><th className="num">Changes since</th></tr>
            </thead>
            <tbody>
              {cal.data.map((c) => (
                <tr key={c.group_id}>
                  <td><Link href={`/groups/${c.group_id}`}>{c.group_id}</Link> {c.inn}</td>
                  <td><Badge level={c.final_class} /></td>
                  <td><span className={`badge ${STATUS_BADGE[c.status] ?? "OUT"}`}>{c.status}</span></td>
                  <td>{c.last_plan_id ? `v${c.last_plan_id} · ${c.last_plan_on}` : "—"}</td>
                  <td>{c.next_review ?? "now"}</td>
                  <td className="num">{c.changes || ""}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      </div>
      <div className="box">
      <h2>Saved plans<Info k="plan_versions" /></h2>
      {versions.data && versions.data.length === 0 && <p className="muted">No plan saved yet. Save one from the Export page.</p>}
      {versions.data && versions.data.length > 0 && (
        <>
          <DataTable
            fill
            rows={versions.data.map((v) => ({
              Version: `v${v.id}`, Products: v.group_ids.join(", "), Saved: v.created_at.replace("T", " ").slice(0, 16),
              By: v.user, Reason: v.reason, "As of": v.as_of,
            }))}
          />
          <p className="small" style={{ margin: 0 }}>
            Download:{" "}
            {versions.data.map((v) => (
              <span key={v.id} style={{ marginRight: 10 }}>
                v{v.id} <DownloadLink path={`/plan-versions/${v.id}/file?format=pdf`}>PDF</DownloadLink> · <DownloadLink path={`/plan-versions/${v.id}/file?format=docx`}>Word</DownloadLink>
              </span>
            ))}
          </p>
          <Compare versions={versions.data.map((v) => v.id)} />
        </>
      )}
      </div>
      </div>
    </>
  );
}

function Compare({ versions }: { versions: number[] }) {
  const { datasetId, asOf } = useSettings();
  const [a, setA] = useState(versions[versions.length - 1]);
  const [b, setB] = useState<number | "">("");
  const diff = useApi(
    async () =>
      unwrap(await api.GET("/datasets/{dataset_id}/plan-versions/compare", {
        params: { path: { dataset_id: datasetId }, query: { as_of: asOf, a, ...(b === "" ? {} : { b }) } },
      })),
    [datasetId, asOf, a, b],
  );
  return (
    <div className="panel box" style={{ flex: "1 1 0" }}>
      <h3 style={{ margin: 0 }}>Compare</h3>
      <div className="row">
        <label>From<br /><select value={a} onChange={(e) => setA(Number(e.target.value))}>{versions.map((v) => <option key={v} value={v}>v{v}</option>)}</select></label>
        <label>To<br />
          <select value={b} onChange={(e) => setB(e.target.value === "" ? "" : Number(e.target.value))}>
            <option value="">today&apos;s data</option>
            {versions.map((v) => <option key={v} value={v}>v{v}</option>)}
          </select>
        </label>
      </div>
      {diff.data && (diff.data.length === 0
        ? <div className="alert ok">No difference.</div>
        : <DataTable fill rows={diff.data.map((d) => ({ Product: d.group_id, Area: d.area, Item: d.item, Before: d.before, After: d.after }))} />)}
    </div>
  );
}

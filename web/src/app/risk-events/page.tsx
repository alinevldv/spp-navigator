"use client";
// Risk events (PLAN.md step 48): events you record or import, the sites they hit and the products
// that would run short. The API matches and calculates; this page shows it.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Badge, Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const SEVERITY: Record<string, string> = { high: "prio-0", medium: "prio-1", low: "prio-2" };

export default function RiskEventsPage() {
  const { datasetId, asOf } = useSettings();
  const [chosen, setChosen] = useState<string | null>(null);
  const { data, error, loading } = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/risk-events", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const shown = data?.find((v) => v.event_id === chosen) ?? data?.[0];
  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Risk events<Info k="risk_events" /></h1>
        <span className="small muted">Recorded by you · <Link href="/company-data?table=risk_events">add or import events</Link></span>
      </div>
      <Loading error={error} loading={loading && !data} />
      {data && data.length === 0 && <p className="muted">No event recorded. Add one under Company data → Risk events, or paste several from a spreadsheet.</p>}
      {data && data.length > 0 && (
        <div className="cols" style={{ gridTemplateColumns: "minmax(300px, 2fr) minmax(0, 3fr)" }}>
          <div className="box panel">
            <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Events">
              <table className="compact">
                <thead><tr><th>Event</th><th>Status</th><th>Hits</th></tr></thead>
                <tbody>
                  {data.map((v) => (
                    <tr key={v.event_id} className={`click ${shown?.event_id === v.event_id ? "selected" : ""}`} onClick={() => setChosen(v.event_id)}>
                      <td>
                        <button className="linklike" aria-pressed={shown?.event_id === v.event_id} onClick={() => setChosen(v.event_id)}><b>{v.event_id}</b></button> {v.title}
                        <div className="small muted">{v.kind} · {v.starts_on ?? "?"} → {v.expected_end ?? "unknown"}</div>
                      </td>
                      <td><span className={`badge ${SEVERITY[v.severity] ?? ""}`}>{v.severity}</span><br /><span className="small">{v.status}</span></td>
                      <td>{v.sites.join(", ") || "—"}{v.expected_shortage && <div className="small" style={{ color: "var(--high)" }}><b>shortage expected</b></div>}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          {shown && (
            <div className="box panel">
              <h2 style={{ margin: 0 }}>{shown.event_id} {shown.title}</h2>
              <div className="small muted">
                Sites matched by {shown.matched_by}: {shown.sites.join(", ") || "none"} · lasts about {shown.months} more months
              </div>
              <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Products hit">
                <table className="compact">
                  <thead><tr><th>Product</th><th>Site</th><th className="num">Volume lost</th><th className="num">Stock lasts</th><th>Supply back after</th><th className="num">Units short</th></tr></thead>
                  <tbody>
                    {shown.status === "closed" && <tr><td colSpan={6} className="muted">Closed: no effect calculated.</td></tr>}
                    {shown.status !== "closed" && shown.impacts.length === 0 && <tr><td colSpan={6} className="muted">None of the matched sites supplies a product with stock data.</td></tr>}
                    {shown.impacts.map((i) => (
                      <tr key={`${i.group_id}-${i.site_id}`}>
                        <td><Link href={`/groups/${i.group_id}`}><b>{i.group_id}</b></Link> {i.final_class && <Badge level={i.final_class} />}</td>
                        <td>{i.site_id}</td>
                        <td className="num">{i.lost_share_pct}%</td>
                        <td className="num">{i.survive_months ?? "12+"} months</td>
                        <td className="small">{i.back_after_months} months ({i.how_back})</td>
                        <td className="num" style={{ color: i.short_units ? "var(--high)" : undefined }}>{i.short_units ? i.short_units.toLocaleString() : "—"}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}
    </>
  );
}

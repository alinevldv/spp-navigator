"use client";
// Stress test (PLAN.md step 46): every site stopped in turn, time to survive against time to recover.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Badge, Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function StressTestPage() {
  const { datasetId, asOf } = useSettings();
  const [site, setSite] = useState<string | null>(null);
  const { data, error, loading } = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/stress-test", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const chosen = site ?? data?.sites[0]?.site_id ?? null;
  const rows = (data?.exposures ?? []).filter((e) => e.site_id === chosen);
  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Stress test<Info k="stress_test" /></h1>
        {data && <span className="small muted">Each site stopped in turn · next {data.horizon_months} months · lead times are company estimates<Info k="lead_times" /></span>}
      </div>
      <Loading error={error} loading={loading && !data} />
      {data && (
        <div className="cols">
          <div className="box panel">
            <h2>Sites, most damaging first</h2>
            <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Sites by impact">
              <table className="compact">
                <thead><tr><th>Site</th><th className="num">Products</th><th>Left short</th><th className="num">Worst gap (months)</th><th className="num">Units short</th></tr></thead>
                <tbody>
                  {data.sites.map((s) => (
                    <tr key={s.site_id} className={`click ${chosen === s.site_id ? "selected" : ""}`} onClick={() => setSite(s.site_id)}>
                      <td><button className="linklike" aria-pressed={chosen === s.site_id} onClick={() => setSite(s.site_id)}><b>{s.site_id}</b></button> {s.name}<br /><span className="small muted">{s.country}</span></td>
                      <td className="num">{s.groups}</td>
                      <td>{s.groups_short.length ? s.groups_short.join(", ") : <span className="muted">none</span>}{s.high_short.length > 0 && <div className="small"><b>{s.high_short.length} HIGH</b></div>}</td>
                      <td className="num">{s.worst_gap_months || ""}</td>
                      <td className="num">{s.short_units ? s.short_units.toLocaleString() : ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div className="box panel">
            <h2>If {chosen} stopped</h2>
            <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Products if the site stopped">
              <table className="compact">
                <thead><tr><th>Product</th><th className="num">Volume lost</th><th className="num">Survive (months)</th><th className="num">Recover (months)</th><th>Way back</th><th className="num">Gap</th></tr></thead>
                <tbody>
                  {rows.map((e) => (
                    <tr key={e.group_id}>
                      <td><Link href={`/groups/${e.group_id}`}><b>{e.group_id}</b></Link> {e.final_class && <Badge level={e.final_class} />}</td>
                      <td className="num">{e.lost_share_pct}%</td>
                      <td className="num">{e.survive_months ?? `> ${data.horizon_months}`}</td>
                      <td className="num">{e.recover_months}</td>
                      <td className="small">{e.recovery_route}</td>
                      <td className="num" style={{ color: e.gap_months ? "var(--high)" : undefined }}>{e.gap_months || "—"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

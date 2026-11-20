"use client";
// Suppliers' own sources (PLAN.md step 44): hidden single sources behind diversified sites, the
// sub-suppliers serving most products, and how much is mapped. The API does the analysis.
import Link from "next/link";
import { Info } from "@/components/Info";
import { Badge, Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function SubTierPage() {
  const { datasetId, asOf } = useSettings();
  const { data, error, loading } = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/sub-tier", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const mapped = data?.coverage.reduce((n, c) => n + c.sites_mapped, 0) ?? 0;
  const total = data?.coverage.reduce((n, c) => n + c.sites_external, 0) ?? 0;
  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Suppliers&apos; sources<Info k="sub_tier" /></h1>
        {data && <span className="small muted">Sources known for {mapped} of {total} active substance supplies · suppliers add them through their <Link href="/suppliers">confirmation link</Link></span>}
      </div>
      <Loading error={error} loading={loading && !data} />
      {data && (
        <div className="cols wide-left">
          <div className="box panel">
            <h2>Hidden and shared sources</h2>
            <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Sub-tier findings">
              <table className="compact">
                <thead><tr><th>Product</th><th>Material</th><th>Input</th><th>Source</th><th>Sites relying on it</th><th>Finding</th></tr></thead>
                <tbody>
                  {data.findings.length === 0 && <tr><td colSpan={6} className="muted">No shared sources among the mapped suppliers.</td></tr>}
                  {data.findings.map((f, i) => (
                    <tr key={`${f.group_id}-${f.material}-${f.input}-${f.source}-${i}`}>
                      <td><Link href={`/groups/${f.group_id}`}><b>{f.group_id}</b></Link> {f.final_class && <Badge level={f.final_class} />}</td>
                      <td>{f.material}</td>
                      <td>{f.input}</td>
                      <td>{f.source}<br /><span className="small muted">{f.country}</span></td>
                      <td>{f.sites_using.join(", ")}<br /><span className="small muted">{f.sites_using.length} of {f.sites_total}</span></td>
                      <td><span className={`badge ${f.kind === "hidden single source" ? "prio-0" : "prio-1"}`}>{f.kind}</span></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <div className="stack">
            <div className="box panel">
              <h2>Sub-suppliers by products served</h2>
              <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Sub-suppliers">
                <table className="compact">
                  <thead><tr><th>Source</th><th>Inputs</th><th>Products</th></tr></thead>
                  <tbody>
                    {data.sub_suppliers.map((s) => (
                      <tr key={`${s.source}-${s.country}`}>
                        <td>{s.source}<br /><span className="small muted">{s.country} · via {s.via_sites.join(", ")}</span></td>
                        <td>{s.inputs.join(", ")}</td>
                        <td>{s.groups.join(", ")}{s.high_groups.length > 0 && <div className="small"><b>{s.high_groups.length} HIGH</b></div>}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="box panel">
              <h2>Not mapped yet</h2>
              <ul className="fill dash-list" tabIndex={0} aria-label="Supplies with unknown sources">
                {data.coverage.filter((c) => c.unmapped.length > 0).map((c) => (
                  <li key={c.group_id}><b>{c.group_id}</b> <span className="small muted">{c.sites_mapped} of {c.sites_external} known · missing {c.unmapped.join(", ")}</span></li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

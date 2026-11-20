"use client";
// Portfolio: every product group with its classes, review flag and open issues.
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Info } from "@/components/Info";
import { RiskMatrix } from "@/components/RiskMatrix";
import { Badge, Loading, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const CLASSES = ["HIGH", "MEDIUM", "LOW", "OUT OF SCOPE"];

export default function PortfolioPage() {
  const { datasetId, asOf } = useSettings();
  const router = useRouter();
  const [classes, setClasses] = useState<string[]>(CLASSES);
  const [country, setCountry] = useState("");
  const [cell, setCell] = useState<{ key: string; groups: string[] } | null>(null);
  const matrix = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/risk-matrix", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const { data, error, loading } = useApi(
    async () =>
      unwrap(await api.GET("/datasets/{dataset_id}/portfolio", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const toggle = (c: string) => setClasses((cs) => (cs.includes(c) ? cs.filter((x) => x !== c) : [...cs, c]));

  return (
    <>
      <h1>Portfolio {data && <span className="small muted" style={{ fontWeight: 400 }}>{data.dataset_name} · assessed as of {data.as_of}</span>}</h1>
      <Loading error={error} loading={loading && !data} />
      {data && data.rows.length === 0 && (
        <div className="alert warn">
          This dataset has no product groups yet. Add them in <Link href="/company-data">Data and governance → Company data</Link>.
        </div>
      )}
      {data && data.rows.length > 0 && (
        <>
          <div className="tiles" data-tour="tiles">
            <Tile label="In scope" value={data.summary.in_scope} info="in_scope" />
            <Tile label="High" value={data.summary.HIGH} info="final_class" />
            <Tile label="Medium" value={data.summary.MEDIUM} info="final_class" />
            <Tile label="Low" value={data.summary.LOW} info="final_class" />
            <Tile label="Out of scope" value={data.summary.out_of_scope} info="out_of_scope" />
            <Tile label="Needs review" value={data.summary.needs_review} info="needs_review" />
            <Tile label="Export blocked" value={data.summary.export_blocked} info="export_blocked" />
          </div>
          <div className="cols" style={{ gridTemplateColumns: "minmax(0, 7fr) minmax(300px, 3fr)" }}>
            <div className="box" data-tour="portfolio">
              <div className="row">
                {CLASSES.map((c) => (
                  <button key={c} className={`chip ${classes.includes(c) ? "on" : ""}`} onClick={() => toggle(c)} aria-pressed={classes.includes(c)}>
                    {c}
                  </button>
                ))}
                <select aria-label="Marketed in" value={country} onChange={(e) => setCountry(e.target.value)}>
                  <option value="">All countries</option>
                  {data.countries.map((c) => <option key={c} value={c}>{c}</option>)}
                </select>
              </div>
              <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Product groups">
                <table>
                  <thead>
                    <tr>
                      <th>Group</th><th>Active substance</th><th>Form</th>
                      <th>Patient impact<Info k="patient_impact" /></th>
                      <th>Supply risk<Info k="supply_risk" /></th>
                      <th>Final class<Info k="final_class" /></th>
                      <th>Review<Info k="needs_review" /></th>
                      <th>Near<Info k="near_threshold" /></th>
                      <th className="num">EU share %<Info k="eu_share" /></th>
                      <th className="num">Notifications<Info k="notifications" /></th>
                      <th className="num">Complete<Info k="completeness_meter" /></th>
                      <th className="num">Completeness issues<Info k="completeness_issues" /></th>
                      <th className="num">Data gaps<Info k="data_gaps" /></th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.rows
                      .filter((r) => classes.includes(r.final_class) && (!country || r.markets.includes(country)) && (!cell || cell.groups.includes(r.group)))
                      .map((r) => (
                        <tr key={r.group} className="click" onClick={() => router.push(`/groups/${r.group}`)}>
                          <td><b>{r.group}</b></td>
                          <td>{r.inn}</td>
                          <td>{r.form}</td>
                          <td><Badge level={r.patient_impact} /></td>
                          <td><Badge level={r.supply_risk} /></td>
                          <td><Badge level={r.final_class} /></td>
                          <td>{r.review_status === "decided" ? "✅ decided" : r.needs_review ? `⚠️ ${r.review_status ?? "open"}` : ""}</td>
                          <td>{r.near_threshold ? "⚠️ near" : ""}</td>
                          <td className="num">{r.eu_share_pct?.toFixed(1) ?? ""}</td>
                          <td className="num">{r.notifications ?? ""}</td>
                          <td className="num">{r.completeness_pct === null || r.completeness_pct === undefined ? "" : `${r.completeness_pct}%`}</td>
                          <td className="num">{r.completeness_issues || ""}</td>
                          <td className="num">{r.data_gaps || ""}</td>
                        </tr>
                      ))}
                  </tbody>
                </table>
              </div>
              <p className="small muted" style={{ margin: 0 }}>Click a row to open the product.</p>
            </div>
            <div className="box" data-tour="risk-matrix">
              <h2>Risk matrix<Info k="risk_matrix" /></h2>
              {matrix.data && (
                <RiskMatrix grid={matrix.data} selected={cell?.key ?? null} onSelect={(key, groups) => setCell(key ? { key, groups } : null)} />
              )}
              {cell && <p className="small">Showing the {cell.groups.length} group(s) in cell {cell.key.replace("-", " impact × ")} supply risk. <button className="secondary" onClick={() => setCell(null)}>Show all</button></p>}
              <p className="small muted" style={{ margin: 0 }}>
                What HIGH, MEDIUM and LOW mean<Info k="levels" /> · how the classes combine<Info k="matrix" />
              </p>
            </div>
          </div>
        </>
      )}
    </>
  );
}

"use client";
// Stock and tender early warning (step 17): signals for measure M-02 from data already loaded.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Badge, Loading, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const LEVEL_BADGE: Record<string, string> = { red: "HIGH", amber: "MEDIUM", ok: "LOW" };

export default function EarlyWarningPage() {
  const { datasetId, asOf } = useSettings();
  const [shortOnly, setShortOnly] = useState(false);
  const w = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/early-warning", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  return (
    <>
      <h1>Early warnings <span className="small muted" style={{ fontWeight: 400 }}>stock cover and tender commitments: early detection of supply problems (measure M-02)</span></h1>
      <Loading error={w.error} loading={w.loading && !w.data} />
      {w.data && (
        <>
          <div className="tiles">
            <Tile label="Red: under 1 month" value={w.data.stock.filter((s) => s.level === "red").length} info="stock_warning" />
            <Tile label="Amber: under target" value={w.data.stock.filter((s) => s.level === "amber").length} info="stock_warning" />
            <Tile label="Tenders short of stock obligation" value={w.data.tenders.filter((t) => t.meets_stock_obligation === false).length} info="stock_obligation" />
            <Tile label="Tenders renewing within 12 months" value={w.data.tenders.filter((t) => t.renews_within_12_months).length} />
          </div>
          <div className="cols">
          <div className="box">
          <h2>Stock<Info k="stock_warning" /></h2>
          <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Stock">
            <table>
              <thead>
                <tr>
                  <th>Product</th><th>Status</th><th className="num">Cover (months)</th><th className="num">Target</th>
                  <th className="num">Seasonal cover<Info k="seasonal_outlook" /></th><th>Next 3 months demand</th><th>Final class</th>
                </tr>
              </thead>
              <tbody>
                {w.data.stock.map((s) => (
                  <tr key={s.group_id}>
                    <td><Link href={`/groups/${s.group_id}`}>{s.group_id}</Link> {s.inn}</td>
                    <td><span className={`badge ${LEVEL_BADGE[s.level]}`}>{s.level}</span></td>
                    <td className="num">{s.cover_months.toFixed(1)}</td>
                    <td className="num">{s.target_months.toFixed(1)}</td>
                    <td className="num">{s.seasonal_cover_months === null || s.seasonal_cover_months === undefined ? "—" : s.seasonal_cover_months.toFixed(1)}</td>
                    <td className="small">{Object.entries(s.seasonal_factors).slice(0, 3).map(([m, f]) => `${m.slice(5)}: ${f >= 1 ? "+" : ""}${Math.round((f - 1) * 100)}%`).join(" · ")}</td>
                    <td><Badge level={s.final_class} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </div>
          <div className="box">
          <h2>Tender contracts<Info k="stock_obligation" /></h2>
          <label className="small"><input type="checkbox" checked={shortOnly} onChange={(e) => setShortOnly(e.target.checked)} /> Only contracts short of their stock obligation</label>
          <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Tender contracts">
            <table>
              <thead>
                <tr>
                  <th>Product</th><th>Country</th><th>Customer</th><th className="num">Share of country %</th><th>Ends</th>
                  <th>Penalty</th><th className="num">Stock obligation (months)</th><th className="num">Cover</th><th>Meets obligation</th>
                </tr>
              </thead>
              <tbody>
                {w.data.tenders.filter((t) => !shortOnly || t.meets_stock_obligation === false).map((t, i) => (
                  <tr key={i}>
                    <td><Link href={`/groups/${t.group_id}`}>{t.group_id}</Link></td>
                    <td>{t.country}</td><td>{t.customer_name}</td>
                    <td className="num">{t.share_of_country_volume_pct}</td>
                    <td>{t.contract_end ?? ""}</td>
                    <td>{t.penalty_clause ? "yes" : "no"}</td>
                    <td className="num">{t.stock_obligation_months}</td>
                    <td className="num">{t.cover_months ?? ""}</td>
                    <td>{t.meets_stock_obligation === null || t.meets_stock_obligation === undefined ? "no stock data" : t.meets_stock_obligation ? "yes" : <b style={{ color: "var(--danger)" }}>short</b>}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          </div>
          </div>
        </>
      )}
    </>
  );
}

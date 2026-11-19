"use client";
// Country view (step 19): everything about one Member State, since authorities ask per country.
import Link from "next/link";
import { useEffect, useState } from "react";
import { Info } from "@/components/Info";
import { Badge, DataTable, Loading, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function CountryPage() {
  const { datasetId, asOf } = useSettings();
  const [country, setCountry] = useState("MT");
  useEffect(() => {
    const preset = new URLSearchParams(window.location.search).get("c");
    if (preset) setCountry(preset.toUpperCase());
  }, []);
  const portfolio = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/portfolio", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  const v = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/countries/{country}", { params: { path: { dataset_id: datasetId, country }, query: { as_of: asOf } } })),
    [datasetId, asOf, country],
  );
  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Country view<Info k="country_view" /></h1>
        <select aria-label="Country" value={country} onChange={(e) => setCountry(e.target.value)}>
          {(portfolio.data?.countries ?? [country]).map((c) => <option key={c}>{c}</option>)}
        </select>
      </div>
      <Loading error={v.error} loading={v.loading && !v.data} />
      {v.data && (
        <>
          <div className="row" style={{ alignItems: "center" }}>
            <span className="small muted">
              {v.data.in_eu ? "EU Member State" : v.data.in_scope_area ? "EEA country (in scope, not counted for EU market share)" : "Outside the EU/EEA: no SPP obligation here"}
            </span>
          </div>
          <div className="tiles">
            <Tile label="Products marketed" value={v.data.products.length} />
            <Tile label="Share above 50% here" value={v.data.products.filter((p) => p.local_share_above_threshold).length} info="local_share" />
            <Tile label="On a national critical list" value={v.data.products.filter((p) => p.national_lists.length).length} info="national_list" />
            <Tile label="Tenders" value={v.data.tenders.length} info="stock_obligation" />
            <Tile label="Shortages notified here" value={v.data.shortages.length} info="notifications" />
          </div>
          <div className="cols wide-left">
            <div className="box">
              <h2>Products</h2>
              <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Products">
                <table>
                  <thead>
                    <tr>
                      <th>Product</th><th>Legal status</th><th>Final class<Info k="final_class" /></th>
                      <th className="num">Local share %<Info k="local_share" /></th><th>National list</th><th className="num">Cover (months)</th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.data.products.map((p) => (
                      <tr key={p.group_id}>
                        <td><Link href={`/groups/${p.group_id}`}>{p.group_id}</Link> {p.inn}</td>
                        <td>{p.legal_status}</td>
                        <td><Badge level={p.final_class} /></td>
                        <td className="num">{p.local_share_pct === null || p.local_share_pct === undefined ? "—" : <>{p.local_share_pct.toFixed(1)}{p.local_share_above_threshold && " ⚠️"}</>}</td>
                        <td className="small">{p.national_lists.join("; ")}</td>
                        <td className="num">{p.cover_months ?? ""}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
            <div className="stack">
              <div className="box">
                <h2>Tenders<Info k="stock_obligation" /></h2>
                <DataTable fill rows={v.data.tenders.map((t) => ({
                  Product: t.group_id, Customer: t.customer_name, "Share %": t.share_of_country_volume_pct, Ends: t.contract_end ?? "",
                  Penalty: t.penalty_clause, "Stock oblig.": t.stock_obligation_months,
                  Meets: t.meets_stock_obligation === null || t.meets_stock_obligation === undefined ? "no data" : t.meets_stock_obligation ? "yes" : "short",
                }))} />
              </div>
              <div className="box">
                <h2>Shortages notified here<Info k="notifications" /></h2>
                <DataTable fill rows={v.data.shortages.map((x) => ({
                  Event: x.event_id, Product: x.group_id, Start: x.start_date ?? "", End: x.end_date ?? "open", Authority: x.authority,
                }))} />
              </div>
              {v.data.national_lists.length > 0 && (
                <div className="box" style={{ flex: "0 0 auto" }}>
                  <h2>National critical lists<Info k="national_list" /></h2>
                  {v.data.national_lists.map((n) => (
                    <div key={String(n.list_name)} className="small">{String(n.list_name)} · {String(n.version)} · {String(n.atc)} {String(n.substance)}</div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </>
  );
}

"use client";
// Compare two datasets (PLAN.md step 38): classes per product group side by side, and every
// difference in what the plans say and rest on. Useful with a copied dataset changed as a scenario.
import { useState } from "react";
import { Info } from "@/components/Info";
import { Badge, Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function ComparePage() {
  const { datasetId, asOf } = useSettings();
  const datasets = useApi(async () => unwrap(await api.GET("/datasets")), []);
  const [a, setA] = useState<number | null>(null);
  const [b, setB] = useState<number | null>(null);
  const [onlyChanged, setOnlyChanged] = useState(true);
  const [group, setGroup] = useState<string | null>(null);
  const list = datasets.data ?? [];
  const left = a ?? datasetId;
  const right = b ?? list.find((d) => d.id !== left)?.id ?? left;
  const cmp = useApi(
    async () => unwrap(await api.GET("/compare", { params: { query: { a: left, b: right, as_of: asOf } } })),
    [left, right, asOf],
  );
  const rows = (cmp.data?.groups ?? []).filter((g) => !onlyChanged || g.differences > 0 || g.class_changed);
  const diffs = (cmp.data?.differences ?? []).filter((d) => !group || d.group_id === group);

  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Compare datasets<Info k="compare" /></h1>
        <label className="small">Dataset A{" "}
          <select value={left} onChange={(e) => (setA(Number(e.target.value)), setGroup(null))}>
            {list.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
        <label className="small">Dataset B{" "}
          <select value={right} onChange={(e) => (setB(Number(e.target.value)), setGroup(null))}>
            {list.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </label>
        <label className="small"><input type="checkbox" checked={onlyChanged} onChange={(e) => setOnlyChanged(e.target.checked)} /> Only groups that differ</label>
      </div>
      {list.length < 2 && <div className="alert warn">There is only one dataset. Copy it under Data and governance → Datasets, change the copy, then compare.</div>}
      <Loading error={cmp.error} loading={cmp.loading && !cmp.data} />
      {cmp.data && (
        <div className="cols">
          <div className="box panel">
            <h2>Product groups</h2>
            <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Compared groups">
              <table className="compact">
                <thead><tr><th>Group</th><th>Substance</th><th>Final class A</th><th>Final class B</th><th>Supply risk A → B</th><th className="num">Differences</th></tr></thead>
                <tbody>
                  {rows.length === 0 && <tr><td colSpan={6} className="muted">No differences between A and B.</td></tr>}
                  {rows.map((g) => (
                    <tr key={g.group} className={`click ${group === g.group ? "selected" : ""}`} onClick={() => setGroup(group === g.group ? null : g.group)}>
                      <td><button className="linklike" aria-pressed={group === g.group}>{g.group}</button></td>
                      <td>{g.inn}</td>
                      <td>{g.in_a ? <Badge level={g.a_final_class} /> : <span className="muted">not in A</span>}</td>
                      <td>{g.in_b ? <Badge level={g.b_final_class} /> : <span className="muted">not in B</span>}{g.class_changed && g.in_a && g.in_b && <b> changed</b>}</td>
                      <td>{g.a_supply_risk ?? "—"} → {g.b_supply_risk ?? "—"}</td>
                      <td className="num">{g.differences || ""}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <p className="small muted" style={{ margin: 0 }}>Click a group to see only its differences.</p>
          </div>
          <div className="box panel">
            <h2>Differences{group ? ` for ${group}` : ""}</h2>
            <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Differences">
              <table className="compact">
                <thead><tr><th>Group</th><th>Area</th><th>Item</th><th>In A</th><th>In B</th></tr></thead>
                <tbody>
                  {diffs.length === 0 && <tr><td colSpan={5} className="muted">None.</td></tr>}
                  {diffs.map((d, i) => (
                    <tr key={`${d.group_id}-${d.area}-${d.item}-${i}`}>
                      <td>{d.group_id}</td><td>{d.area}</td><td>{d.item}</td><td>{d.before}</td><td>{d.after}</td>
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

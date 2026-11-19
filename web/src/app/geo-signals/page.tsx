"use client";
// Geo signals (step 26): public alerts (GDACS hazards, openFDA recalls) matched to our sites.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { DataTable, Loading } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type Signal = Schemas["GeoSignalOut"];
const KIND_BADGE: Record<string, string> = { hazard: "HIGH", "regional watch": "MEDIUM", "quality watch": "MEDIUM" };
const LEVEL_BADGE: Record<string, string> = { Red: "HIGH", Orange: "MEDIUM", Green: "LOW", "Class I": "HIGH", "Class II": "MEDIUM", "Class III": "LOW" };

export default function GeoSignalsPage() {
  const { datasetId, asOf, user } = useSettings();
  const [selected, setSelected] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const data = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/geo-signals", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );

  async function load(kind: "refresh" | "load-sample") {
    setBusy(true);
    const r = kind === "refresh"
      ? await api.POST("/geo-signals/refresh", { body: { user } })
      : await api.POST("/geo-signals/load-sample", { body: { user } });
    setBusy(false);
    if (r.data) setMsg(r.data.map((s) => `${s.source}: ${s.ok ? `${s.events} events` : `failed (${s.error})`}`).join(" · "));
    setSelected(null);
    data.reload();
  }

  const signals = data.data?.signals ?? [];
  const current = signals.find((s) => s.event.event_id === selected) ?? signals[0];
  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Geo signals<Info k="geo_signals" /></h1>
        <button onClick={() => load("refresh")} disabled={!user || busy}>Fetch live feeds</button>
        <button className="secondary" onClick={() => load("load-sample")} disabled={!user || busy}>Load fictional sample</button>
        <span className="small muted">What is sent out<Info k="geo_privacy" /></span>
        {!user && <span className="small muted">Enter your name in the sidebar to fetch.</span>}
      </div>
      <div className="small muted">
        {data.data?.sources.length
          ? data.data.sources.map((s) => `${s.source.toUpperCase()}: ${s.events} events, ${s.origin} data fetched ${s.fetched_at.slice(0, 16).replace("T", " ")} by ${s.fetched_by}`).join(" · ")
          : "No feed fetched yet."}
        {msg && <> · {msg}</>}
      </div>
      <Loading error={data.error} loading={data.loading && !data.data} />
      {data.data && signals.length === 0 && (
        <div className="alert ok">No alert in the fetched feeds touches one of our sites.</div>
      )}
      {current && (
        <div className="cols" style={{ gridTemplateColumns: "minmax(0, 2fr) minmax(0, 3fr)" }}>
          <div className="box">
            <h2>{signals.length} signal(s), most serious first</h2>
            <div className="fill" tabIndex={0} role="region" aria-label="Signals">
              {signals.map((s) => (
                <button key={s.event.event_id} onClick={() => setSelected(s.event.event_id)} aria-pressed={current.event.event_id === s.event.event_id}
                  className={`site ${current.event.event_id === s.event.event_id ? "selected" : ""}`}
                  style={{ display: "block", width: "100%", textAlign: "left", background: "var(--panel)", color: "var(--text)", border: "1px solid var(--line)", borderRadius: 8, padding: "8px 10px", marginBottom: 6, fontWeight: 400 }}>
                  <span className={`badge ${KIND_BADGE[s.kind]}`}>{s.kind}</span>{" "}
                  <span className={`badge ${LEVEL_BADGE[s.event.level] ?? "OUT"}`}>{s.event.level}</span>{" "}
                  <b>{s.event.title}</b>
                  <div className="small muted">
                    {s.sites.length} site(s) · {s.products.length} product(s)
                    {s.shortage_expected.length > 0 && <b style={{ color: "var(--danger)" }}> · shortage expected: {s.shortage_expected.join(", ")}</b>}
                  </div>
                </button>
              ))}
            </div>
          </div>
          <SignalDetail s={current} />
        </div>
      )}
    </>
  );
}

function SignalDetail({ s }: { s: Signal }) {
  const e = s.event;
  return (
    <div className="box panel">
      <h2 style={{ margin: 0 }}>{e.title}</h2>
      <div className="small muted">
        {e.source === "gdacs" ? "GDACS" : "openFDA"} · {e.level} · {e.start ?? ""}{e.end && e.end !== e.start ? ` to ${e.end}` : ""} · {e.countries.join(", ")}{e.city && ` (${e.city})`}
        {e.detail && <> · {e.detail}</>}
        {e.url && <> · <a href={e.url} target="_blank" rel="noreferrer">source</a></>}
      </div>
      {s.kind === "hazard"
        ? <div className="small">Assumed stop of the affected sites: <b>{s.months} month(s)</b> (by alert level, settings file). <Link href="/what-if">Try other durations in What-if</Link></div>
        : <div className="small">A watch: no site stop is assumed. Check with the sites and suppliers concerned.</div>}
      <h3 style={{ margin: "4px 0" }}>Sites</h3>
      <DataTable rows={s.sites.map((h) => ({ Site: `${h.site_id} ${h.name}`, Location: `${h.city}, ${h.country}`, Why: h.reason }))} />
      <h3 style={{ margin: "4px 0" }}>Products</h3>
      <DataTable
        fill
        info={{ "Final class": "final_class", "Gap (months)": "gap_months" }}
        rows={s.products.map((p) => ({
          Product: `${p.group_id} ${p.inn}`,
          "Final class": p.final_class,
          ...(s.kind === "hazard"
            ? {
                "Supply lost %": p.lost_share_pct,
                "Stock lasts (months)": p.cover_months === null || p.cover_months === undefined ? "no data" : Number(p.cover_months).toFixed(1),
                "Gap (months)": Number(p.gap_months ?? 0).toFixed(1),
                "Shortage expected": p.shortage_expected ? "⚠️ yes" : "no",
              }
            : {}),
        }))}
      />
    </div>
  );
}

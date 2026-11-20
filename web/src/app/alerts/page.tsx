"use client";
// Alerts (PLAN.md step 50): watchlists and the digests they produce. The API filters and sends.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const KINDS = ["authority request", "stock", "risk event", "review decision", "plan review", "export", "sign-off", "supplier answer", "supplier", "supplier document", "crisis", "notification"];

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

export default function AlertsPage() {
  const { datasetId, user } = useSettings();
  const watchers = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/watchers", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const roles = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/tasks", { params: { path: { dataset_id: datasetId } } })).roles, [datasetId]);
  const [chosen, setChosen] = useState<number | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [form, setForm] = useState({ name: "", email: "", role: "", products: "", kinds: [] as string[], min_priority: "soon" as "urgent" | "soon" | "to do", frequency: "daily" as "daily" | "weekly" });
  const shown = watchers.data?.find((w) => w.id === chosen) ?? watchers.data?.[0];
  const preview = useApi(
    async () => (shown ? unwrap(await api.GET("/datasets/{dataset_id}/watchers/{watcher_id}/preview", { params: { path: { dataset_id: datasetId, watcher_id: shown.id } } })) : null),
    [datasetId, shown?.id],
  );

  async function add() {
    const r = await api.POST("/datasets/{dataset_id}/watchers", {
      params: { path: { dataset_id: datasetId } },
      body: { ...form, name: form.name || user, user, products: form.products.split(/[,; ]+/).filter(Boolean) },
    });
    if (r.error || !r.data) return setMsg({ ok: false, text: problem(r.error) });
    setMsg({ ok: true, text: `Watchlist for ${r.data.name} saved.` });
    setChosen(r.data.id);
    watchers.reload();
  }
  async function sendNow(id: number) {
    const r = await api.POST("/datasets/{dataset_id}/alerts/run", { params: { path: { dataset_id: datasetId } }, body: { user, watcher_id: id } });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: r.data?.sent ? "Digest sent: it is in the Outbox." : "Nothing new since the last digest, so nothing was sent." });
    preview.reload();
    watchers.reload();
  }
  async function remove(id: number) {
    await api.DELETE("/datasets/{dataset_id}/watchers/{watcher_id}", { params: { path: { dataset_id: datasetId, watcher_id: id } } });
    setChosen(null);
    watchers.reload();
  }

  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Alerts<Info k="alerts" /></h1>
        <span className="small muted">Digests land in the <Link href="/suppliers">Outbox</Link> (no mail server in this demo)</span>
      </div>
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <div className="cols">
        <div className="stack">
          <div className="box panel">
            <h2 style={{ margin: 0 }}>Watchlists</h2>
            <Loading error={watchers.error} loading={!watchers.data} />
            <ul className="fill dash-list" tabIndex={0} aria-label="Watchlists">
              {watchers.data?.length === 0 && <li className="muted small">No watchlist yet.</li>}
              {watchers.data?.map((w) => (
                <li key={w.id} className="supplier-line">
                  <button className="linklike" aria-pressed={shown?.id === w.id} onClick={() => setChosen(w.id)}><b>{w.name}</b></button>
                  <span className="small muted truncate">{w.email} · {w.role || "all roles"} · {w.min_priority}+ · {w.frequency}{w.products.length ? ` · ${w.products.join(", ")}` : ""}</span>
                  <button className="secondary" onClick={() => remove(w.id)} disabled={!user} aria-label={`Delete watchlist of ${w.name}`}>Delete</button>
                </li>
              ))}
            </ul>
          </div>
          <div className="panel">
            <h2 style={{ margin: 0 }}>New watchlist</h2>
            <div className="grid4">
              <label className="small">Name<br /><input aria-label="Watchlist name" value={form.name} placeholder={user} onChange={(e) => setForm({ ...form, name: e.target.value })} /></label>
              <label className="small">E-mail<br /><input aria-label="Watchlist e-mail" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="name@company.example" /></label>
              <label className="small">Role<br />
                <select aria-label="Watchlist role" value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })}>
                  <option value="">All roles</option>
                  {(roles.data ?? []).map((r) => <option key={r}>{r}</option>)}
                </select>
              </label>
              <label className="small">Products (optional)<br /><input aria-label="Watchlist products" value={form.products} placeholder="G01, G02" onChange={(e) => setForm({ ...form, products: e.target.value })} /></label>
              <label className="small">From priority<br />
                <select aria-label="Watchlist priority" value={form.min_priority} onChange={(e) => setForm({ ...form, min_priority: e.target.value as typeof form.min_priority })}>
                  <option value="urgent">urgent only</option><option value="soon">soon and urgent</option><option value="to do">everything</option>
                </select>
              </label>
              <label className="small">How often<br />
                <select aria-label="Watchlist frequency" value={form.frequency} onChange={(e) => setForm({ ...form, frequency: e.target.value as typeof form.frequency })}>
                  <option value="daily">daily</option><option value="weekly">weekly</option>
                </select>
              </label>
            </div>
            <fieldset className="small" style={{ border: 0, padding: 0, margin: "6px 0" }}>
              <legend className="muted">Only these kinds (optional)</legend>
              {KINDS.map((k) => (
                <label key={k} style={{ marginRight: 10, whiteSpace: "nowrap" }}>
                  <input type="checkbox" checked={form.kinds.includes(k)} onChange={(e) => setForm({ ...form, kinds: e.target.checked ? [...form.kinds, k] : form.kinds.filter((x) => x !== k) })} /> {k}
                </label>
              ))}
            </fieldset>
            <button onClick={add} disabled={!user || !form.email.includes("@")}>Save watchlist</button>
          </div>
        </div>
        <div className="box panel">
          <div className="row" style={{ alignItems: "center" }}>
            <h2 style={{ margin: 0 }}>Next digest{shown ? ` for ${shown.name}` : ""}</h2>
            {shown && <button style={{ marginLeft: "auto" }} disabled={!user} onClick={() => sendNow(shown.id)}>Send now</button>}
          </div>
          {shown && preview.data && (
            <p className="small muted" style={{ margin: 0 }}>
              {preview.data.new.length} new of {preview.data.matching} matching · {preview.data.due ? "due now" : `next ${shown.frequency} run`} · last sent {shown.last_sent_at?.slice(0, 16).replace("T", " ") ?? "never"}
            </p>
          )}
          <ul className="fill dash-list" tabIndex={0} aria-label="Next digest">
            {shown && preview.data?.new.length === 0 && <li className="muted small">Nothing new since the last digest.</li>}
            {preview.data?.new.map((t, i) => (
              <li key={`${t.title}-${i}`}>
                <span className={`dot prio-${["urgent", "soon", "to do"].indexOf(t.priority)}`} aria-hidden="true" />
                <Link href={t.link}>{t.title}</Link> <span className="small muted">· {t.detail}</span>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </>
  );
}

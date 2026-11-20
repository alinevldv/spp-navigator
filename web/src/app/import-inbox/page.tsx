"use client";
// Import inbox (PLAN.md step 47): exports from other systems mapped onto tables, previewed, and
// applied only when someone approves. The API reads, maps and compares; this page shows it.
import { useState } from "react";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type Batch = Schemas["ImportBatchOut"];
type Rule = { from?: string; value?: string; lookup?: string };

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

const ACTION_CLASS: Record<string, string> = { problem: "prio-0", change: "prio-1", add: "LOW", remove: "prio-0", same: "prio-2" };

export default function ImportInboxPage() {
  const { datasetId, user } = useSettings();
  const profiles = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/import-profiles", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const batches = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/imports", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const [chosen, setChosen] = useState<number | null>(null);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const shown = batches.data?.find((b) => b.id === chosen) ?? batches.data?.[0];

  async function decide(b: Batch, how: "apply" | "discard") {
    const r = how === "apply"
      ? await api.POST("/datasets/{dataset_id}/imports/{batch_id}/apply", { params: { path: { dataset_id: datasetId, batch_id: b.id } }, body: { user } })
      : await api.POST("/datasets/{dataset_id}/imports/{batch_id}/discard", { params: { path: { dataset_id: datasetId, batch_id: b.id } }, body: { user } });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: how === "apply" ? `Applied ${b.file_name}: ${r.data?.summary}. Every change is in the change history and can be undone.` : `Discarded ${b.file_name}.` });
    batches.reload();
  }

  return (
    <>
      <div className="row" style={{ alignItems: "baseline" }}>
        <h1 style={{ margin: 0 }}>Import inbox<Info k="import_inbox" /></h1>
        <span className="small muted">Exports from your ERP or regulatory system, previewed before anything changes.</span>
      </div>
      {!user && <div className="alert warn">Enter your name in the sidebar to set up profiles or apply imports.</div>}
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <div className="cols" style={{ gridTemplateColumns: "minmax(320px, 2fr) minmax(0, 3fr)" }}>
        <div className="stack">
          <Profiles list={profiles.data ?? []} onChange={profiles.reload} onError={(t) => setMsg({ ok: false, text: t })} />
          <Receive list={profiles.data ?? []} onDone={(b) => (setChosen(b.id), batches.reload(), setMsg({ ok: true, text: `Received ${b.file_name}: check the preview, then apply.` }))} onError={(t) => setMsg({ ok: false, text: t })} />
        </div>
        <div className="box panel">
          <div className="row" style={{ alignItems: "center" }}>
            <h2 style={{ margin: 0 }}>Received files</h2>
            <select aria-label="Received file" value={shown?.id ?? ""} onChange={(e) => setChosen(Number(e.target.value))}>
              {(batches.data ?? []).map((b) => <option key={b.id} value={b.id}>{b.file_name} · {b.status} · {b.received_at.slice(0, 16).replace("T", " ")}</option>)}
            </select>
          </div>
          <Loading error={batches.error} loading={!batches.data} />
          {batches.data && batches.data.length === 0 && <p className="muted">No file received yet.</p>}
          {shown && (
            <>
              <div className="small">
                Profile <b>{shown.profile_name}</b> → {shown.table} · {shown.received_via}
                {shown.status !== "pending" && <> · <b>{shown.status}</b> by {shown.decided_by}{shown.summary && `: ${shown.summary}`}</>}
              </div>
              {shown.problems.length > 0 && <div className="alert error">The file cannot be read with this profile: {shown.problems.join("; ")}</div>}
              {shown.status === "pending" && (
                <div className="row" style={{ alignItems: "center" }}>
                  {(["change", "add", "remove", "same", "problem"] as const).map((a) => shown.counts[a] ? <span key={a} className={`badge ${ACTION_CLASS[a]}`}>{shown.counts[a]} {a}</span> : null)}
                  <button disabled={!user || shown.problems.length > 0} onClick={() => decide(shown, "apply")} style={{ marginLeft: "auto" }}>Apply</button>
                  <button className="secondary" disabled={!user} onClick={() => decide(shown, "discard")}>Discard</button>
                </div>
              )}
              <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Import preview">
                <table className="compact">
                  <thead><tr><th>Line</th><th>Row</th><th>What happens</th><th>Details</th></tr></thead>
                  <tbody>
                    {shown.status !== "pending" && <tr><td colSpan={4} className="muted">{shown.summary || "Closed."}</td></tr>}
                    {shown.entries.map((e, i) => (
                      <tr key={`${e.key}-${e.line}-${i}`}>
                        <td>{e.line}</td>
                        <td>{e.key}</td>
                        <td><span className={`badge ${ACTION_CLASS[e.action]}`}>{e.action}</span></td>
                        <td className="small">
                          {e.problem}
                          {e.changes.map((c) => <div key={c.field}>{c.field}: {c.old || "—"} → <b>{c.new || "—"}</b></div>)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      </div>
    </>
  );
}

function Profiles({ list, onChange, onError }: { list: Schemas["ImportProfileOut"][]; onChange: () => void; onError: (t: string) => void }) {
  const { datasetId, user } = useSettings();
  const templates = useApi(async () => unwrap(await api.GET("/import-templates")), []);
  const [template, setTemplate] = useState("erp_stock");
  const [draft, setDraft] = useState<Record<string, Rule> | null>(null);
  const t = templates.data?.templates[template] as { title: string; table: string; mapping: Record<string, Rule> } | undefined;
  const mapping = draft ?? t?.mapping ?? {};

  async function save() {
    const r = await api.POST("/datasets/{dataset_id}/import-profiles", {
      params: { path: { dataset_id: datasetId } },
      body: { name: "", template, user, profile: { mapping } },
    });
    if (r.error) return onError(problem(r.error));
    setDraft(null);
    onChange();
  }
  async function remove(id: number) {
    await api.DELETE("/datasets/{dataset_id}/import-profiles/{profile_id}", { params: { path: { dataset_id: datasetId, profile_id: id } } });
    onChange();
  }
  return (
    <div className="box panel">
      <h2 style={{ margin: 0 }}>Profiles</h2>
      <ul className="dash-list" aria-label="Import profiles">
        {list.length === 0 && <li className="muted small">No profile yet: start from a template below.</li>}
        {list.map((p) => (
          <li key={p.id} className="supplier-line">
            <b>{p.name}</b>
            <span className="small muted truncate">→ {p.table} · files starting “{p.file_prefix}” · {p.mode}</span>
            <button className="secondary" disabled={!user} onClick={() => remove(p.id)} aria-label={`Delete profile ${p.name}`}>Delete</button>
          </li>
        ))}
      </ul>
      <div className="row" style={{ alignItems: "center", marginTop: 6 }}>
        <label className="small">New from template{" "}
          <select value={template} onChange={(e) => (setTemplate(e.target.value), setDraft(null))}>
            {Object.entries(templates.data?.templates ?? {}).map(([k, v]) => <option key={k} value={k}>{(v as { title: string }).title}</option>)}
          </select>
        </label>
        <button onClick={save} disabled={!user || !t}>Save profile</button>
      </div>
      {t && (
        <div className="fill" tabIndex={0} role="region" aria-label="Column mapping">
          <table className="compact">
            <thead><tr><th>{t.table} column</th><th>File column</th><th>Translated by</th></tr></thead>
            <tbody>
              {Object.entries(mapping).map(([target, rule]) => (
                <tr key={target}>
                  <td>{target}</td>
                  <td><input aria-label={`File column for ${target}`} value={rule.from ?? ""} onChange={(e) => setDraft({ ...mapping, [target]: { ...rule, from: e.target.value } })} /></td>
                  <td>
                    <select aria-label={`Lookup for ${target}`} value={rule.lookup ?? ""} onChange={(e) => setDraft({ ...mapping, [target]: { ...rule, lookup: e.target.value || undefined } })}>
                      <option value="">—</option>
                      {Object.entries(templates.data?.lookups ?? {}).map(([k, v]) => <option key={k} value={k} title={v}>{k}</option>)}
                    </select>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

function Receive({ list, onDone, onError }: { list: Schemas["ImportProfileOut"][]; onDone: (b: Batch) => void; onError: (t: string) => void }) {
  const { datasetId } = useSettings();
  const [profileId, setProfileId] = useState<number | null>(null);
  const chosen = profileId ?? list[0]?.id ?? null;
  async function upload(file: File | undefined) {
    if (!file || chosen === null) return;
    const r = await api.POST("/datasets/{dataset_id}/imports", {
      params: { path: { dataset_id: datasetId } },
      body: { profile_id: chosen, file_name: file.name, text: await file.text() },
    });
    if (r.error || !r.data) return onError(problem(r.error));
    onDone(r.data);
  }
  return (
    <div className="panel">
      <h2 style={{ margin: 0 }}>Receive a file</h2>
      <div className="row" style={{ alignItems: "center", marginTop: 6 }}>
        <select aria-label="Profile for the file" value={chosen ?? ""} onChange={(e) => setProfileId(Number(e.target.value))} disabled={list.length === 0}>
          {list.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
        </select>
        <input type="file" accept=".csv,.txt" aria-label="Export file" disabled={chosen === null} onChange={(e) => upload(e.target.files?.[0])} />
      </div>
      <p className="small muted" style={{ marginBottom: 0 }}>Or let the server pick files up from its watched folder (set by IT); they appear here the same way.</p>
    </div>
  );
}

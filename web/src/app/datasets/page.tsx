"use client";
// Datasets (PLAN.md step 32): create, import, rename, copy, download and delete whole datasets.
import { useState } from "react";
import { DownloadLink } from "@/components/DownloadLink";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

type Msg = { ok: boolean; text: string } | null;

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

export default function DatasetsPage() {
  const { datasetId, user, set } = useSettings();
  const list = useApi(async () => unwrap(await api.GET("/datasets")), []);
  const [msg, setMsg] = useState<Msg>(null);
  const [editing, setEditing] = useState<{ id: number; action: "rename" | "copy" | "delete"; text: string } | null>(null);

  function done(text: string, selectId?: number) {
    setMsg({ ok: true, text });
    setEditing(null);
    list.reload();
    if (selectId !== undefined) set({ datasetId: selectId });
  }

  async function run() {
    if (!editing) return;
    const path = { dataset_id: editing.id };
    if (editing.action === "rename") {
      const r = await api.PATCH("/datasets/{dataset_id}", { params: { path }, body: { name: editing.text, user } });
      return r.error ? setMsg({ ok: false, text: problem(r.error) }) : done(`Renamed to "${r.data?.name}".`);
    }
    if (editing.action === "copy") {
      const r = await api.POST("/datasets/{dataset_id}/copy", { params: { path }, body: { name: editing.text, user } });
      return r.error || !r.data ? setMsg({ ok: false, text: problem(r.error) }) : done(`Copied as "${r.data.name}" and selected.`, r.data.id);
    }
    const r = await api.DELETE("/datasets/{dataset_id}", { params: { path, query: { confirm_name: editing.text } } });
    if (r.error) return setMsg({ ok: false, text: problem(r.error) });
    const rest = (list.data ?? []).filter((d) => d.id !== editing.id);
    done(`Deleted "${editing.text}".`, editing.id === datasetId && rest.length ? rest[0].id : undefined);
  }

  return (
    <>
      <h1>Datasets<Info k="datasets" /></h1>
      {!user && <div className="alert warn">Enter your name in the sidebar to create, import, rename, copy or delete datasets.</div>}
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <div className="cols wide-left">
        <div className="box panel">
          <h2>All datasets</h2>
          <Loading error={list.error} loading={!list.data} />
          <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Datasets">
            <table className="compact">
              <thead><tr><th>Name</th><th>Created</th><th>By</th><th>Actions</th></tr></thead>
              <tbody>
                {(list.data ?? []).map((d) => (
                  <tr key={d.id}>
                    <td>{d.name}{d.id === datasetId && <b className="small"> (selected)</b>}</td>
                    <td>{d.imported_at.slice(0, 10)}</td>
                    <td>{d.imported_by}</td>
                    <td>
                      <div className="row" style={{ gap: 6 }}>
                        {d.id !== datasetId && <button className="secondary" onClick={() => set({ datasetId: d.id })}>Select</button>}
                        <button className="secondary" disabled={!user} onClick={() => setEditing({ id: d.id, action: "rename", text: d.name })}>Rename</button>
                        <button className="secondary" disabled={!user} onClick={() => setEditing({ id: d.id, action: "copy", text: `${d.name} (copy)` })}>Copy</button>
                        <DownloadLink className="button secondary" path={`/datasets/${d.id}/csv`}>Download CSV</DownloadLink>
                        <button className="secondary danger" disabled={!user} onClick={() => setEditing({ id: d.id, action: "delete", text: "" })}>Delete</button>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {editing && (
            <form className="row" onSubmit={(e) => { e.preventDefault(); run(); }} aria-label="Dataset action">
              <label style={{ flex: 1 }} className="small">
                {editing.action === "rename" && "New name"}
                {editing.action === "copy" && "Name of the copy (data, sign-offs and review decisions are copied; history and stored plans are not)"}
                {editing.action === "delete" && `To delete "${list.data?.find((d) => d.id === editing.id)?.name}" and everything stored with it, type its name. This cannot be undone.`}
                <br />
                <input value={editing.text} onChange={(e) => setEditing({ ...editing, text: e.target.value })} style={{ width: "100%" }} autoFocus />
              </label>
              <button type="submit" className={editing.action === "delete" ? "danger" : ""} disabled={!editing.text.trim()}>
                {editing.action === "rename" ? "Rename" : editing.action === "copy" ? "Copy" : "Delete for good"}
              </button>
              <button type="button" className="secondary" onClick={() => setEditing(null)}>Cancel</button>
            </form>
          )}
        </div>
        <div className="stack">
          <NewEmpty onDone={done} />
          <ImportFiles onDone={done} onError={(text) => setMsg({ ok: false, text })} />
        </div>
      </div>
    </>
  );
}

function NewEmpty({ onDone }: { onDone: (text: string, id?: number) => void }) {
  const { user } = useSettings();
  const [name, setName] = useState("");
  const [err, setErr] = useState("");
  async function create() {
    const r = await api.POST("/datasets", { body: { name, user } });
    if (r.error || !r.data) return setErr(problem(r.error));
    setName("");
    setErr("");
    onDone(`Created "${r.data.name}" and selected it. Fill it in under Company data.`, r.data.id);
  }
  return (
    <div className="panel">
      <h2>New empty dataset</h2>
      <div className="row">
        <input aria-label="Empty dataset name" placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} />
        <button onClick={create} disabled={!user || !name.trim()}>Create</button>
      </div>
      {err && <p className="small" style={{ color: "var(--high)" }}>{err}</p>}
    </div>
  );
}

function ImportFiles({ onDone, onError }: { onDone: (text: string, id?: number) => void; onError: (text: string) => void }) {
  const { user } = useSettings();
  const [name, setName] = useState("");
  const [files, setFiles] = useState<Record<string, string>>({});
  async function choose(list: FileList | null) {
    const out: Record<string, string> = {};
    for (const f of Array.from(list ?? [])) out[f.name] = await f.text();
    setFiles(out);
  }
  async function upload() {
    const r = await api.POST("/datasets/import", { body: { name, user, files } });
    if (r.error || !r.data) return onError(problem(r.error));
    setName("");
    setFiles({});
    onDone(`Imported "${r.data.name}" from ${Object.keys(files).length} file(s) and selected it.`, r.data.id);
  }
  const count = Object.keys(files).length;
  return (
    <div className="panel">
      <h2>Import CSV files</h2>
      <p className="small muted" style={{ marginTop: 0 }}>
        One file per table, named like the downloaded ones (sites.csv, products.csv, …). A downloaded dataset can be imported again this way.
      </p>
      <div className="stack" style={{ gap: 6 }}>
        <input type="file" multiple accept=".csv" aria-label="CSV files" onChange={(e) => choose(e.target.files)} />
        <div className="row">
          <input aria-label="Imported dataset name" placeholder="Name" value={name} onChange={(e) => setName(e.target.value)} />
          <button onClick={upload} disabled={!user || !name.trim() || count === 0}>Import {count || ""} file{count === 1 ? "" : "s"}</button>
        </div>
      </div>
    </div>
  );
}

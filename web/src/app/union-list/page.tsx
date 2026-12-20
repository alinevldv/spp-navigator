"use client";
// New Union list versions (step 23): upload, see what would change, then activate.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { DataTable, Loading } from "@/components/ui";
import { API_URL, api, apiFetch, unwrap, whoHeaders } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function UnionListPage() {
  const { user } = useSettings();
  const [msg, setMsg] = useState<string | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const versions = useApi(async () => unwrap(await api.GET("/union-lists")), []);

  async function upload(file: File) {
    // The file goes as the request body (no form encoding needed).
    const res = await apiFetch(`${API_URL}/union-lists?user=${encodeURIComponent(user)}`, { method: "POST", body: await file.arrayBuffer(), headers: whoHeaders() });
    const body = await res.json();
    if (!res.ok) setMsg(typeof body.detail === "string" ? body.detail : "Not uploaded.");
    else {
      setMsg(`Uploaded: ${body.title} (${body.reference}), ${body.entries} entries. Not active yet.`);
      setSelected(body.id);
      versions.reload();
    }
  }
  async function activate(id: number) {
    const r = await api.POST("/union-lists/{uid}/activate", { params: { path: { uid: id } }, body: { user } });
    setMsg(r.error ? "Not activated." : id ? `Version ${id} is now used for scoring.` : "Back to the built-in Union list file.");
    versions.reload();
  }
  const anyActive = versions.data?.some((v) => v.active);
  return (
    <>
      <h1>Union list versions<Info k="union_list_update" /></h1>
      <p className="muted">Scoring uses: {anyActive ? "an uploaded version (marked active below)" : "the built-in EMA list, version 2.1 (revision 2)"}.</p>
      <div className="panel">
        <label>Upload a new Union list (EMA&apos;s XLSX file)<br />
          <input type="file" accept=".xlsx" disabled={!user} onChange={(e) => e.target.files?.[0] && upload(e.target.files[0])} />
        </label>
        {!user && <div className="small muted">Enter your name in the sidebar to upload.</div>}
      </div>
      {msg && <div className="alert ok">{msg}</div>}
      <Loading error={versions.error} loading={versions.loading && !versions.data} />
      {versions.data && versions.data.length > 0 && (
        <div className="table-wrap" tabIndex={0} role="region" aria-label="Table" style={{ marginTop: 12 }}>
          <table>
            <thead><tr><th>Version</th><th>Reference</th><th>Published</th><th className="num">Entries</th><th>Uploaded</th><th>Status</th><th /></tr></thead>
            <tbody>
              {versions.data.map((v) => (
                <tr key={v.id}>
                  <td>{v.id}</td><td>{v.title} ({v.reference})</td><td>{v.published_on ?? ""}</td><td className="num">{v.entries}</td>
                  <td>{v.uploaded_at.slice(0, 16).replace("T", " ")} by {v.uploaded_by}</td>
                  <td>{v.active ? <b>active</b> : "kept"}</td>
                  <td className="row" style={{ gap: 6 }}>
                    <button className="secondary" onClick={() => setSelected(v.id)}>See impact</button>
                    {v.active
                      ? <button className="secondary" onClick={() => activate(0)} disabled={!user}>Use built-in file</button>
                      : <button onClick={() => activate(v.id)} disabled={!user}>Activate</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {selected !== null && <Impact uid={selected} />}
    </>
  );
}

function Impact({ uid }: { uid: number }) {
  const { datasetId, asOf } = useSettings();
  const imp = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/union-lists/{uid}/impact", { params: { path: { dataset_id: datasetId, uid }, query: { as_of: asOf } } })),
    [datasetId, asOf, uid],
  );
  if (!imp.data) return <Loading error={imp.error} loading={imp.loading} />;
  const c = imp.data.changes;
  return (
    <div className="panel" style={{ marginTop: 14 }}>
      <h2 style={{ marginTop: 0 }}>Impact of version {uid}</h2>
      <p>
        {c.added.length} entr{c.added.length === 1 ? "y" : "ies"} added{c.added.length ? ` (${c.added.join(", ")})` : ""} ·{" "}
        {c.removed.length} removed{c.removed.length ? ` (${c.removed.join(", ")})` : ""} · {c.routes_changed.length} with changed routes
      </p>
      {c.routes_changed.length > 0 && (
        <DataTable rows={c.routes_changed.map((r) => ({ ATC: r.atc, Substance: r.substance, "Routes added": (r.added_routes as string[]).join(", "), "Routes removed": (r.removed_routes as string[]).join(", ") }))} />
      )}
      <h3>Products whose scores would change<Info k="pi1" /></h3>
      {imp.data.groups.length === 0 ? <div className="alert ok">No product in this portfolio would change.</div> : (
        <DataTable
          info={{ "Final class": "final_class" }}
          rows={imp.data.groups.map((g) => ({ Product: `${g.group_id} ${g.inn}`, "PI-1": `${g.pi1_before} → ${g.pi1_after}`, "Final class": g.final_before === g.final_after ? `${g.final_before} (unchanged)` : `⚠️ ${g.final_before} → ${g.final_after}` }))}
        />
      )}
      {imp.data.triggers.length > 0 && (
        <p className="small">Plans to review: {[...new Set(imp.data.triggers.map((t) => t.group_id))].map((g, i) => <span key={g}>{i > 0 && ", "}<Link href={`/groups/${g}`}>{g}</Link></span>)}</p>
      )}
    </div>
  );
}

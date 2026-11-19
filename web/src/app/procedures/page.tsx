"use client";
// Procedure library (step 20): company SOPs that M-02 to M-04 cite, their version and who cites them.
import Link from "next/link";
import { useState } from "react";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function ProceduresPage() {
  const { datasetId, asOf, user } = useSettings();
  const [msg, setMsg] = useState<string | null>(null);
  const lib = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/procedures", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } } })),
    [datasetId, asOf],
  );
  async function newVersion(pid: string) {
    if (!window.confirm(`Record a new version of ${pid}? Every plan citing it will need its measures signed off again.`)) return;
    const r = await api.POST("/datasets/{dataset_id}/procedures/{pid}/new-version", {
      params: { path: { dataset_id: datasetId, pid }, query: { as_of: asOf } },
      body: { user },
    });
    if (r.error || !r.data) setMsg("Not recorded.");
    else {
      setMsg(`${pid}: ${r.data.old_doc_ref} → ${r.data.new_doc_ref}. Plans to review: ${r.data.groups_to_review.join(", ")}. `
        + `${r.data.cleared_signoffs.length} sign-off(s) cleared.`);
      lib.reload();
    }
  }
  return (
    <>
      <h1>Procedure library<Info k="procedure_library" /></h1>
      <p className="muted">Company procedures cited by measures M-02 to M-04, stored once and linked to every plan.</p>
      {!user && <div className="alert warn">Enter your name in the sidebar to record a new version.</div>}
      {msg && <div className="alert ok">{msg}</div>}
      <Loading error={lib.error} loading={lib.loading && !lib.data} />
      {lib.data?.map((p) => (
        <div key={p.procedure_id} className="panel" style={{ marginBottom: 12 }}>
          <div className="row" style={{ justifyContent: "space-between", alignItems: "center" }}>
            <div>
              <b>{p.procedure_id}</b> {p.title}
              <div className="small muted">
                {p.doc_ref} · version {p.version || "not stated"} · {p.scope}-wide
                {p.last_changed && ` · last changed ${p.last_changed.slice(0, 10)} by ${p.last_changed_by}`}
              </div>
            </div>
            <button className="secondary" onClick={() => newVersion(p.procedure_id)} disabled={!user}>Record new version</button>
          </div>
          <div className="small" style={{ marginTop: 8 }}>
            Cited by {p.cited_by.length} measure(s):{" "}
            {p.cited_by.map((c, i) => (
              <span key={`${c.group_id}-${c.measure_code}`}>
                {i > 0 && ", "}
                <Link href={`/groups/${c.group_id}`}>{c.group_id}</Link> {c.measure_code}
              </span>
            ))}
          </div>
        </div>
      ))}
    </>
  );
}

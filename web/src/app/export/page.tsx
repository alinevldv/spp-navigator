"use client";
import { Info } from "@/components/Info";
// Export the SPP as Word or PDF, or see what blocks it (R-G-8, R-MM-1, R-G-4).
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import Link from "next/link";
import { GroupPicker } from "@/components/GroupPicker";
import { Loading } from "@/components/ui";
import { API_URL, api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function ExportPage() {
  return (
    <Suspense fallback={<p className="muted">Loading…</p>}>
      <Export />
    </Suspense>
  );
}

// One zip of plans for a class or a country; blocked products are listed, not exported (step 23).
function BatchExport() {
  const { datasetId, asOf } = useSettings();
  const [finalClass, setFinalClass] = useState<"" | "HIGH" | "MEDIUM" | "LOW">("HIGH");
  const [country, setCountry] = useState("");
  const [msg, setMsg] = useState<string | null>(null);
  async function run() {
    setMsg("Building…");
    const r = await api.POST("/datasets/{dataset_id}/batch-export", {
      params: { path: { dataset_id: datasetId }, query: { as_of: asOf } },
      body: { group_ids: [], final_class: finalClass || null, country: country.trim().toUpperCase() || null },
      parseAs: "blob",
    });
    if (r.error || !r.data) return setMsg("Nothing exported: no product matches.");
    const url = URL.createObjectURL(r.data as Blob);
    Object.assign(document.createElement("a"), { href: url, download: `SPP_batch_${asOf}.zip` }).click();
    URL.revokeObjectURL(url);
    const exported = r.response.headers.get("x-exported") || "none";
    const skipped = r.response.headers.get("x-skipped") || "none";
    setMsg(`Exported: ${exported}. Not exported (see index.txt in the zip): ${skipped}.`);
  }
  return (
    <div className="panel" style={{ marginTop: 20 }}>
      <h2 style={{ marginTop: 0 }}>Batch export<Info k="batch_export" /></h2>
      <div className="row">
        <label>Final class<br />
          <select value={finalClass} onChange={(e) => setFinalClass(e.target.value as typeof finalClass)}>
            <option value="">any</option><option>HIGH</option><option>MEDIUM</option><option>LOW</option>
          </select>
        </label>
        <label>Marketed in (optional)<br /><input value={country} onChange={(e) => setCountry(e.target.value)} placeholder="e.g. FR" style={{ width: 90 }} /></label>
        <button onClick={run}>Download zip</button>
      </div>
      {msg && <p className="small">{msg}</p>}
    </div>
  );
}

// Keep this export as a plan version with its inputs (step 21).
function SaveVersion({ groups }: { groups: string[] }) {
  const { datasetId, asOf, user } = useSettings();
  const [reason, setReason] = useState<"request" | "review" | "change" | "other">("review");
  const [msg, setMsg] = useState<string | null>(null);
  async function save() {
    const r = await api.POST("/datasets/{dataset_id}/plan-versions", {
      params: { path: { dataset_id: datasetId }, query: { as_of: asOf } },
      body: { group_ids: groups, reason, user },
    });
    setMsg(r.error ? "Not saved." : `Saved as plan version v${(r.data as { id: number }).id}.`);
  }
  return (
    <div className="row" style={{ marginTop: 12 }}>
      <label>Save as a plan version<Info k="plan_versions" /><br />
        <select value={reason} onChange={(e) => setReason(e.target.value as typeof reason)}>
          <option value="review">Periodic review</option>
          <option value="request">Authority request</option>
          <option value="change">After a change</option>
          <option value="other">Other</option>
        </select>
      </label>
      <button onClick={save} disabled={!user}>Save version</button>
      {!user && <span className="small muted">Enter your name in the sidebar.</span>}
      {msg && <span className="small">{msg} <Link href="/plans">Plans and reviews</Link></span>}
    </div>
  );
}

function Export() {
  const params = useSearchParams();
  const { datasetId, asOf, user } = useSettings();
  const [gid, setGid] = useState(params.get("group") ?? "G01");
  const [extra, setExtra] = useState<string[]>([]);
  const [done, setDone] = useState<{ format: string; seconds: string } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const groups = [gid, ...extra];
  const check = useApi(
    async () =>
      unwrap(await api.GET("/datasets/{dataset_id}/export-check", { params: { path: { dataset_id: datasetId }, query: { group_ids: groups, as_of: asOf } } })),
    [datasetId, asOf, groups.join(",")],
  );

  async function download(format: "pdf" | "docx") {
    setBusy(true);
    setError(null);
    try {
      const { data, error: err, response } = await api.POST("/datasets/{dataset_id}/export", {
        params: { path: { dataset_id: datasetId }, query: { as_of: asOf } },
        body: { group_ids: groups, format },
        parseAs: "blob",
      });
      if (err || !data) throw new Error(`Export failed (${response.status})`);
      const name = /filename="([^"]+)"/.exec(response.headers.get("content-disposition") ?? "")?.[1] ?? `SPP.${format}`;
      const url = URL.createObjectURL(data as Blob);
      const a = Object.assign(document.createElement("a"), { href: url, download: name });
      a.click();
      URL.revokeObjectURL(url);
      setDone({ format, seconds: response.headers.get("x-export-seconds") ?? "?" });
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <h1>Export SPP<Info k="export" /></h1>
      <p className="muted">
        Builds the Shortage Prevention Plan in the structure of EMA&apos;s template (EMA/122659/2026). After a request the MAH has two days to submit (R-G-3).
      </p>
      <div className="row">
        <GroupPicker value={gid} onChange={(g) => (setGid(g), setExtra([]), setDone(null))} inScopeOnly />
        <a
          className="button secondary"
          href={`${API_URL}/datasets/${datasetId}/groups/${gid}/evidence-pack?as_of=${asOf}&user=${encodeURIComponent(user || "unknown")}`}
          download
        >
          Download evidence pack
        </a>
        <Info k="evidence_pack" />
      </div>
      <Loading error={check.error} loading={check.loading && !check.data} />
      {check.data && (
        <>
          {check.data.shareable_groups.length > 0 && (
            <div style={{ margin: "12px 0" }}>
              <div className="small muted">Add groups that share this supply chain (R-G-4, same finished-product sites)<Info k="grouping" />:</div>
              <div className="row" style={{ marginTop: 6 }}>
                {check.data.shareable_groups.map((g) => (
                  <button key={g} className={`chip ${extra.includes(g) ? "on" : ""}`} aria-pressed={extra.includes(g)}
                    onClick={() => setExtra((xs) => (xs.includes(g) ? xs.filter((x) => x !== g) : [...xs, g]))}>
                    {g}
                  </button>
                ))}
              </div>
            </div>
          )}
          {check.data.blockers.length > 0 ? (
            <div className="alert error">
              <b>Export blocked.</b><Info k="export_blocked" /> Fill in or justify these first (R-G-8):
              <ul>{check.data.blockers.map((b) => <li key={b}>{b}</li>)}</ul>
            </div>
          ) : (
            <>
              <div className="alert ok">Complete: ready to export {groups.join(" + ")}.</div>
              <div className="row">
                <button onClick={() => download("pdf")} disabled={busy}>Download PDF</button>
                <button className="secondary" onClick={() => download("docx")} disabled={busy}>Download Word (.docx)</button>
              </div>
              <SaveVersion groups={groups} />
            </>
          )}
        </>
      )}
      {done && <div className="tiles" style={{ maxWidth: 260 }}><div className="tile"><div className="label">Export took ({done.format})</div><div className="value">{Number(done.seconds).toFixed(2)} s</div></div></div>}
      {error && <div className="alert error">{error}</div>}
      <BatchExport />
    </>
  );
}

"use client";
import { Info } from "@/components/Info";
// Export the SPP as Word or PDF, or see what blocks it (R-G-8, R-MM-1, R-G-4).
import { useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { GroupPicker } from "@/components/GroupPicker";
import { Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export default function ExportPage() {
  return (
    <Suspense fallback={<p className="muted">Loading…</p>}>
      <Export />
    </Suspense>
  );
}

function Export() {
  const params = useSearchParams();
  const { datasetId, asOf } = useSettings();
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
            </>
          )}
        </>
      )}
      {done && <div className="tiles" style={{ maxWidth: 260 }}><div className="tile"><div className="label">Export took ({done.format})</div><div className="value">{Number(done.seconds).toFixed(2)} s</div></div></div>}
      {error && <div className="alert error">{error}</div>}
    </>
  );
}

"use client";
// Oversight (PLAN.md step 52): the yearly summary senior management reviews and acknowledges.
import Link from "next/link";
import { useState } from "react";
import { useSession } from "@/components/AppShell";
import { Info } from "@/components/Info";
import { Loading, Tile } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

function problem(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  return typeof detail === "string" ? detail : "Something went wrong.";
}

export default function OversightPage() {
  const { datasetId, user } = useSettings();
  const session = useSession();
  const o = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/oversight", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);

  async function acknowledge() {
    const r = await api.POST("/datasets/{dataset_id}/oversight", { params: { path: { dataset_id: datasetId } }, body: { user } });
    setMsg(r.error ? { ok: false, text: problem(r.error) } : { ok: true, text: "Your review is recorded." });
    o.reload();
  }

  const d = o.data;
  return (
    <>
      <h1>Oversight summary<Info k="oversight" /></h1>
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`} role="status">{msg.text}</div>}
      <Loading error={o.error} loading={!d} />
      {d && (
        <>
          <p className={d.due ? "" : "muted"}>
            {d.last_on ? <>Last reviewed by <b>{d.last_by}</b> on {d.last_on}.</> : "Not reviewed yet."}{" "}
            {d.due ? <b>A review is due (every {d.every_months} months).</b> : `Next one due within ${d.every_months} months of that.`}
          </p>
          <div className="tiles">
            <Tile label="Products in scope" value={d.products_in_scope} />
            <Tile label="HIGH" value={d.classes.HIGH ?? 0} />
            <Tile label="MEDIUM" value={d.classes.MEDIUM ?? 0} />
            <Tile label="LOW" value={d.classes.LOW ?? 0} />
          </div>
          <div className="tiles">
            <Tile label="Cases waiting for a decision" value={<Link href="/review-triggers">{d.open_reviews}</Link>} />
            <Tile label="Plans due for review" value={<Link href="/plans">{d.plans_to_review}</Link>} />
            <Tile label="Exports still blocked" value={<Link href="/tasks">{d.exports_blocked}</Link>} />
            <Tile label="Urgent tasks" value={<Link href="/tasks">{d.urgent_tasks}</Link>} />
            <Tile label="Shortages in the last 12 months" value={d.shortages_12_months} />
          </div>
          <div className="panel">
            <button onClick={acknowledge} disabled={!user}>I have reviewed this summary</button>
            <p className="small muted" style={{ margin: "6px 0 0" }}>
              {session.roles.includes("Senior management") ? "Recorded under your name in the change history." : "Only Senior management can record the review."}
            </p>
          </div>
        </>
      )}
    </>
  );
}

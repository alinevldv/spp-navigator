"use client";
// First-plan checklist (PLAN.md step 36): for one product group, the steps from a new product to an
// exportable plan, in order, each with its status and a link to where it is done.
import Link from "next/link";
import { useEffect, useState } from "react";
import { GroupPicker } from "@/components/GroupPicker";
import { Info } from "@/components/Info";
import { Loading } from "@/components/ui";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

const ICON: Record<string, string> = { done: "✅", "to do": "⬜", "not needed": "➖" };

export default function ChecklistPage() {
  const { datasetId, asOf } = useSettings();
  const [gid, setGid] = useState("G01");
  useEffect(() => {
    const preset = new URLSearchParams(window.location.search).get("group");
    if (preset) setGid(preset);
  }, []);
  const { data, error, loading } = useApi(
    async () => unwrap(await api.GET("/datasets/{dataset_id}/groups/{gid}/checklist", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } })),
    [datasetId, asOf, gid],
  );
  const next = data?.findIndex((i) => i.status === "to do") ?? -1;
  const done = data?.filter((i) => i.status === "done").length ?? 0;

  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Checklist<Info k="plan_checklist" /></h1>
        <GroupPicker value={gid} onChange={setGid} />
        {data && <span className="small muted">{done} of {data.filter((i) => i.status !== "not needed").length} steps done</span>}
      </div>
      <Loading error={error} loading={loading && !data} />
      {data && (
        <div className="table-wrap fill" tabIndex={0} role="region" aria-label="Checklist steps">
          <table>
            <thead><tr><th>Status</th><th>Step</th><th>Details</th><th><span className="sr-only">Where</span></th></tr></thead>
            <tbody>
              {data.map((item, i) => (
                <tr key={item.step} className={i === next ? "selected" : ""}>
                  <td><span aria-hidden="true">{ICON[item.status]}</span> {item.status}{i === next && <b> · next</b>}</td>
                  <td>{item.step}</td>
                  <td className="muted">{item.detail}</td>
                  <td><Link href={item.link}>{item.status === "to do" ? "Do it" : "Open"}<span className="sr-only">: {item.step}</span> →</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}

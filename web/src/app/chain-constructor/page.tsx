"use client";
// Supply chain constructor (step 27): model a product's supply chain in a draft, see the effect at once,
// save drafts, and apply one to the data. All scoring happens on the server with the real rules.
import { useEffect, useRef, useState, type ReactNode } from "react";
import { GroupPicker } from "@/components/GroupPicker";
import { Info } from "@/components/Info";
import { SupplyMapView } from "@/components/SupplyMapView";
import { Badge, DataTable, Loading, Tabs } from "@/components/ui";
import { api, unwrap, type Schemas } from "@/lib/api";
import { useSettings } from "@/lib/settings";

type Chain = Schemas["Chain"];
type Link = Schemas["ChainLink"];
type Evaluation = Schemas["ChainEvaluation"];
type Catalog = Schemas["Catalog"];
type Draft = Schemas["ChainDraft"];

export default function ConstructorPage() {
  const { datasetId, asOf, user } = useSettings();
  const [gid, setGid] = useState("G02");
  const [base, setBase] = useState<Chain | null>(null);
  const [chain, setChain] = useState<Chain | null>(null);
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [ev, setEv] = useState<Evaluation | null>(null);
  const [drafts, setDrafts] = useState<Draft[]>([]);
  const [draftId, setDraftId] = useState<number | null>(null);
  const [draftName, setDraftName] = useState("");
  const [msg, setMsg] = useState<{ ok: boolean; text: string } | null>(null);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);

  async function load() {
    setError(null);
    try {
      const start = unwrap(await api.GET("/datasets/{dataset_id}/constructor/{gid}", { params: { path: { dataset_id: datasetId, gid }, query: { as_of: asOf } } }));
      setBase(start.chain);
      setChain(start.chain);
      setCatalog(start.catalog);
      setEv(start.evaluation);
      setDraftId(null);
      setDrafts(unwrap(await api.GET("/datasets/{dataset_id}/constructor/{gid}/drafts", { params: { path: { dataset_id: datasetId, gid } } })));
    } catch (e) {
      setError((e as Error).message);
    }
  }
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { load(); }, [datasetId, asOf, gid]);

  // Re-score the draft shortly after each change.
  function update(next: Chain) {
    setChain(next);
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(async () => {
      const r = await api.POST("/datasets/{dataset_id}/constructor/evaluate", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } }, body: { chain: next } });
      if (r.data) setEv(r.data);
    }, 400);
  }

  async function save() {
    if (!chain) return;
    const r = await api.POST("/datasets/{dataset_id}/constructor/drafts", { params: { path: { dataset_id: datasetId } }, body: { name: draftName, chain, user } });
    if (r.error) return setMsg({ ok: false, text: "Not saved: give the draft a name." });
    setDraftId((r.data as { id: number }).id);
    setDrafts(unwrap(await api.GET("/datasets/{dataset_id}/constructor/{gid}/drafts", { params: { path: { dataset_id: datasetId, gid } } })));
    setMsg({ ok: true, text: `Draft "${draftName}" saved.` });
  }

  async function apply() {
    if (!chain || !window.confirm(`Write this draft into the data for ${gid}? The change is logged and the Supply chain map sign-off is cleared.`)) return;
    const r = await api.POST("/datasets/{dataset_id}/constructor/apply", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } }, body: { chain, user, draft_id: draftId } });
    if (r.error || !r.data) {
      const detail = (r.error as { detail?: { problems?: string[] } | string })?.detail;
      return setMsg({ ok: false, text: typeof detail === "object" && detail?.problems ? `Not applied: ${detail.problems.join("; ")}` : "Not applied." });
    }
    setMsg({ ok: true, text: `Applied: ${r.data.changes.length} change(s). ${r.data.cleared_signoffs.length} sign-off(s) cleared.` });
    await load();
  }

  function openDraft(id: number | null) {
    const d = drafts.find((x) => x.id === id);
    setDraftId(id);
    setDraftName(d?.name ?? "");
    update(d ? d.chain : base!);
  }

  return (
    <>
      <div className="row" style={{ alignItems: "center" }}>
        <h1 style={{ margin: 0 }}>Supply chain constructor<Info k="constructor" /></h1>
        <GroupPicker value={gid} onChange={(g) => { setGid(g); setMsg(null); }} inScopeOnly />
        <select aria-label="Draft" value={draftId ?? ""} onChange={(e) => openDraft(e.target.value === "" ? null : Number(e.target.value))}>
          <option value="">Current data</option>
          {drafts.map((d) => <option key={d.id} value={d.id}>Draft: {d.name}{d.applied_at ? " (applied)" : ""}</option>)}
        </select>
        <input aria-label="Draft name" placeholder="Draft name" value={draftName} onChange={(e) => setDraftName(e.target.value)} style={{ width: 150 }} />
        <button className="secondary" onClick={save} disabled={!user || !draftName}>Save draft</button>
        <button onClick={apply} disabled={!user || !ev || ev.errors.length > 0 || ev.changes.length === 0}>Apply to data</button>
        <button className="secondary" onClick={() => base && openDraft(null)} disabled={!ev || ev.changes.length === 0}>Reset</button>
      </div>
      {!user && <div className="small muted">Enter your name in the sidebar to save or apply drafts. You can model without it.</div>}
      {msg && <div className={`alert ${msg.ok ? "ok" : "error"}`}>{msg.text}</div>}
      <Loading error={error} loading={!chain && !error} />
      {chain && catalog && ev && (
        <div className="cols" style={{ gridTemplateColumns: "minmax(0, 3fr) minmax(0, 2fr)" }}>
          <Editor chain={chain} catalog={catalog} ev={ev} onChange={update} />
          <Result chain={chain} ev={ev} />
        </div>
      )}
    </>
  );
}

// ---------------------------------------------------------------- editor (left)
type EditorTab = "Sites by step" | "Key inputs" | "Vulnerabilities" | "New sites";

function Editor({ chain, catalog, ev, onChange }: { chain: Chain; catalog: Catalog; ev: Evaluation; onChange: (c: Chain) => void }) {
  const [tab, setTab] = useState<EditorTab>("Sites by step");
  const sites = [...catalog.sites, ...(chain.new_sites ?? []).map((s) => ({ site_id: s.site_id, name: s.name, city: s.city ?? "", country: s.country ?? "" }))];
  return (
    <div className="box panel">
      <Tabs tabs={["Sites by step", "Key inputs", "Vulnerabilities", "New sites"] as EditorTab[]} value={tab} onChange={setTab} />
      <div className="fill" tabIndex={0} role="region" aria-label={`Editor: ${tab}`}>
        {tab === "Sites by step" && <StepsEditor chain={chain} catalog={catalog} sites={sites} ev={ev} onChange={onChange} />}
        {tab === "Key inputs" && <KeyInputsEditor chain={chain} catalog={catalog} sites={sites} onChange={onChange} />}
        {tab === "Vulnerabilities" && <VulnerabilitiesEditor chain={chain} catalog={catalog} sites={sites} onChange={onChange} />}
        {tab === "New sites" && <NewSitesEditor chain={chain} catalog={catalog} onChange={onChange} />}
      </div>
    </div>
  );
}

type SiteOption = { site_id: string; name: string; city: string; country: string };

function SiteSelect({ value, sites, onChange, label }: { value: string; sites: SiteOption[]; onChange: (v: string) => void; label: string }) {
  return (
    <select aria-label={label} value={value} onChange={(e) => onChange(e.target.value)} style={{ maxWidth: 190 }}>
      {!sites.some((s) => s.site_id === value) && <option value={value}>{value} (unknown)</option>}
      {sites.map((s) => <option key={s.site_id} value={s.site_id}>{s.site_id} {s.name} ({s.country})</option>)}
    </select>
  );
}

function StepsEditor({ chain, catalog, sites, ev, onChange }: { chain: Chain; catalog: Catalog; sites: SiteOption[]; ev: Evaluation; onChange: (c: Chain) => void }) {
  const [newStep, setNewStep] = useState(catalog.steps[0].code);
  const [newMaterial, setNewMaterial] = useState("");
  const order = catalog.steps.map((s) => s.code);
  const groups = [...new Set(chain.links.map((l) => `${l.step_code}|${l.material}`))].sort(
    (a, b) => order.indexOf(a.split("|")[0]) - order.indexOf(b.split("|")[0]) || a.localeCompare(b),
  );
  const total = (step: string, material: string) => ev.step_totals.find((t) => t.step_code === step && t.material === material)?.total_pct as number | undefined;
  const setLink = (i: number, patch: Partial<Link>) => onChange({ ...chain, links: chain.links.map((l, k) => (k === i ? { ...l, ...patch } : l)) });
  async function rebalance(step: string, material: string, mode: "proportional" | "even") {
    const r = await api.POST("/constructor/rebalance", { body: { chain, step_code: step, material, mode } });
    if (r.data) onChange(r.data);
  }
  function addSite(step: string, material: string) {
    const used = new Set(chain.links.filter((l) => l.step_code === step && l.material === material).map((l) => l.site_id));
    const free = sites.find((s) => !used.has(s.site_id));
    if (!free) return;
    onChange({ ...chain, links: [...chain.links, { step_code: step, material, site_id: free.site_id, volume_share_pct: 0, approval_status: "submitted", active: false, activation_time_days: null }] });
  }
  return (
    <>
      <p className="small muted" style={{ margin: "4px 0" }}>
        Switched off is not removed<Info k="active_vs_registered" /> · checks<Info k="chain_warnings" />
      </p>
      {groups.map((g) => {
        const [step, material] = g.split("|");
        const t = total(step, material);
        return (
          <div key={g} style={{ borderTop: "1px solid var(--line)", padding: "8px 0" }}>
            <div className="row" style={{ alignItems: "center", justifyContent: "space-between" }}>
              <div>
                <b>{catalog.steps.find((s) => s.code === step)?.name ?? step}</b> · {material}{" "}
                <span className="small" style={{ color: t !== undefined && Math.abs(t - 100) > 0.5 ? "var(--danger)" : "var(--low)" }}>total {t ?? 0}%</span>
              </div>
              <div className="row" style={{ gap: 6 }}>
                <button className="secondary" onClick={() => rebalance(step, material, "proportional")}>Spread proportionally</button>
                <button className="secondary" onClick={() => rebalance(step, material, "even")}>Spread evenly</button>
                <button className="secondary" onClick={() => addSite(step, material)}>+ site</button>
              </div>
            </div>
            <table className="compact" style={{ marginTop: 4 }}>
              <thead>
                <tr><th>Site</th><th className="num">Share %</th><th>Approval</th><th>Active</th><th className="num">Days to activate</th><th><span className="sr-only">Remove</span></th></tr>
              </thead>
              <tbody>
                {chain.links.map((l, i) => (l.step_code !== step || l.material !== material ? null : (
                  <tr key={i}>
                    <td><SiteSelect label={`Site at ${step} ${material}`} value={l.site_id} sites={sites} onChange={(v) => setLink(i, { site_id: v })} /></td>
                    <td className="num"><input aria-label={`Share of ${l.site_id}`} type="number" min={0} max={100} step={1} value={l.volume_share_pct ?? 0} onChange={(e) => setLink(i, { volume_share_pct: Number(e.target.value) })} style={{ width: 58 }} /></td>
                    <td>
                      <select aria-label={`Approval of ${l.site_id}`} value={l.approval_status} onChange={(e) => setLink(i, { approval_status: e.target.value as Link["approval_status"] })}>
                        <option value="approved">approved</option><option value="submitted">submitted</option>
                      </select>
                    </td>
                    <td><input aria-label={`${l.site_id} active`} type="checkbox" checked={!!l.active} onChange={(e) => setLink(i, { active: e.target.checked })} /></td>
                    <td className="num"><input aria-label={`Activation days of ${l.site_id}`} type="number" min={0} value={l.activation_time_days ?? ""} onChange={(e) => setLink(i, { activation_time_days: e.target.value === "" ? null : Number(e.target.value) })} style={{ width: 58 }} /></td>
                    <td><button className="secondary" aria-label={`Remove ${l.site_id} from ${step}`} onClick={() => onChange({ ...chain, links: chain.links.filter((_, k) => k !== i) })}>✕</button></td>
                  </tr>
                )))}
              </tbody>
            </table>
          </div>
        );
      })}
      <div className="row" style={{ borderTop: "1px solid var(--line)", paddingTop: 8 }}>
        <label>New step<br />
          <select value={newStep} onChange={(e) => setNewStep(e.target.value)}>
            {catalog.steps.map((s) => <option key={s.code} value={s.code}>{s.name}</option>)}
          </select>
        </label>
        <label>Material<br /><input value={newMaterial} onChange={(e) => setNewMaterial(e.target.value)} placeholder={newStep === "ActSub" ? "e.g. second API" : "finished product"} /></label>
        <button className="secondary" disabled={!sites.length} onClick={() => {
          const material = newMaterial.trim() || (newStep === "ActSub" ? "active substance" : "finished product");
          onChange({ ...chain, links: [...chain.links, { step_code: newStep, material, site_id: sites[0].site_id, volume_share_pct: 100, approval_status: "approved", active: true, activation_time_days: null }] });
          setNewMaterial("");
        }}>+ step</button>
      </div>
    </>
  );
}

function KeyInputsEditor({ chain, catalog, sites, onChange }: { chain: Chain; catalog: Catalog; sites: SiteOption[]; onChange: (c: Chain) => void }) {
  const items = chain.key_inputs ?? [];
  const set = (i: number, patch: Partial<Schemas["ChainKeyInput"]>) => onChange({ ...chain, key_inputs: items.map((k, n) => (n === i ? { ...k, ...patch } : k)) });
  return (
    <>
      <table>
        <thead><tr><th>Material</th><th>Type</th><th>Supplier</th><th>Single source</th><th /></tr></thead>
        <tbody>
          {items.map((k, i) => (
            <tr key={i}>
              <td><input aria-label="Key input material" value={k.material} onChange={(e) => set(i, { material: e.target.value })} /></td>
              <td><select aria-label="Input type" value={k.input_type} onChange={(e) => set(i, { input_type: e.target.value })}>{catalog.input_types.map((t) => <option key={t}>{t}</option>)}</select></td>
              <td><SiteSelect label="Key input supplier" value={k.supplier_site_id} sites={sites} onChange={(v) => set(i, { supplier_site_id: v })} /></td>
              <td><input aria-label={`${k.material} single source`} type="checkbox" checked={!!k.single_source} onChange={(e) => set(i, { single_source: e.target.checked })} /></td>
              <td><button className="secondary" aria-label={`Remove key input ${k.material}`} onClick={() => onChange({ ...chain, key_inputs: items.filter((_, n) => n !== i) })}>✕</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <button className="secondary" style={{ marginTop: 8 }} onClick={() => onChange({ ...chain, key_inputs: [...items, { material: "New key input", input_type: catalog.input_types[0], supplier_site_id: sites[0].site_id, single_source: false }] })}>+ key input</button>
    </>
  );
}

function VulnerabilitiesEditor({ chain, catalog, sites, onChange }: { chain: Chain; catalog: Catalog; sites: SiteOption[]; onChange: (c: Chain) => void }) {
  const items = chain.vulnerabilities ?? [];
  const set = (i: number, patch: Partial<Schemas["ChainVulnerability"]>) => onChange({ ...chain, vulnerabilities: items.map((v, n) => (n === i ? { ...v, ...patch } : v)) });
  return (
    <>
      <table>
        <thead><tr><th>ID</th><th>Site</th><th>Type</th><th>Description</th><th>Mitigation</th><th>Status</th><th /></tr></thead>
        <tbody>
          {items.map((v, i) => (
            <tr key={i}>
              <td>{v.vulnerability_id}</td>
              <td><SiteSelect label="Vulnerability site" value={v.site_id} sites={sites} onChange={(s) => set(i, { site_id: s })} /></td>
              <td><select aria-label="Vulnerability type" value={v.type} onChange={(e) => set(i, { type: e.target.value })}>{catalog.vulnerability_types.map((t) => <option key={t}>{t}</option>)}</select></td>
              <td><input aria-label="Vulnerability description" value={v.description ?? ""} onChange={(e) => set(i, { description: e.target.value })} /></td>
              <td><input aria-label="Mitigation" value={v.mitigation ?? ""} onChange={(e) => set(i, { mitigation: e.target.value })} placeholder="none yet" /></td>
              <td><select aria-label="Vulnerability status" value={v.status} onChange={(e) => set(i, { status: e.target.value as "open" | "mitigated" })}><option>open</option><option>mitigated</option></select></td>
              <td><button className="secondary" aria-label={`Remove vulnerability ${v.vulnerability_id}`} onClick={() => onChange({ ...chain, vulnerabilities: items.filter((_, n) => n !== i) })}>✕</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <button className="secondary" style={{ marginTop: 8 }} onClick={() => {
        const id = `V-${chain.group_id}-${items.length + 1}`;
        const site = chain.links[0]?.site_id ?? sites[0].site_id;
        onChange({ ...chain, vulnerabilities: [...items, { vulnerability_id: id, site_id: site, step_code: chain.links[0]?.step_code ?? "ActSub", type: catalog.vulnerability_types[0], description: "", mitigation: "", status: "open", identified_on: null }] });
      }}>+ vulnerability</button>
    </>
  );
}

function NewSitesEditor({ chain, catalog, onChange }: { chain: Chain; catalog: Catalog; onChange: (c: Chain) => void }) {
  const items = chain.new_sites ?? [];
  const set = (i: number, patch: Partial<Schemas["ChainSite"]>) => onChange({ ...chain, new_sites: items.map((s, n) => (n === i ? { ...s, ...patch } : s)) });
  const nextId = () => {
    const used = new Set([...catalog.sites.map((s) => s.site_id), ...items.map((s) => s.site_id)]);
    for (let n = 90; n < 1000; n++) if (!used.has(`S${n}`)) return `S${n}`;
    return "S999";
  };
  return (
    <>
      <p className="small muted" style={{ margin: "4px 0" }}>Sites not yet in the data (for example a supplier in qualification). After adding one here, choose it in Sites by step.</p>
      <table>
        <thead><tr><th>ID</th><th>Name</th><th>City</th><th>Country</th><th>Role</th><th /></tr></thead>
        <tbody>
          {items.map((s, i) => (
            <tr key={i}>
              <td><input aria-label="New site ID" value={s.site_id} onChange={(e) => set(i, { site_id: e.target.value.toUpperCase() })} style={{ width: 70 }} /></td>
              <td><input aria-label="New site name" value={s.name} onChange={(e) => set(i, { name: e.target.value })} /></td>
              <td><input aria-label="New site city" value={s.city ?? ""} onChange={(e) => set(i, { city: e.target.value })} style={{ width: 110 }} /></td>
              <td><input aria-label="New site country" value={s.country ?? ""} onChange={(e) => set(i, { country: e.target.value.toUpperCase().slice(0, 2) })} style={{ width: 50 }} /></td>
              <td><input aria-label="New site role" value={s.role ?? ""} onChange={(e) => set(i, { role: e.target.value })} /></td>
              <td><button className="secondary" aria-label={`Remove new site ${s.site_id}`} onClick={() => onChange({ ...chain, new_sites: items.filter((_, n) => n !== i) })}>✕</button></td>
            </tr>
          ))}
        </tbody>
      </table>
      <button className="secondary" style={{ marginTop: 8 }} onClick={() => onChange({ ...chain, new_sites: [...items, { site_id: nextId(), name: "New site (fictional)", city: "", country: "", role: "supplier", relationship: "supplier", gmp_status: "in qualification" }] })}>+ new site</button>
    </>
  );
}

// ---------------------------------------------------------------- result (right)
type ResultTab = "Result" | "Map" | "What-if" | "Changes";

function Result({ chain, ev }: { chain: Chain; ev: Evaluation }) {
  const [tab, setTab] = useState<ResultTab>("Result");
  return (
    <div className="box panel">
      <Tabs tabs={["Result", "Map", "What-if", `Changes`] as ResultTab[]} value={tab} onChange={setTab} />
      <div className="fill" tabIndex={0} role="region" aria-label={`Draft: ${tab}`}>
        {tab === "Result" && <Scores ev={ev} />}
        {tab === "Map" && <SupplyMapView map={ev.map} />}
        {tab === "What-if" && <DraftWhatIf chain={chain} />}
        {tab === "Changes" && (ev.changes.length ? <ul>{ev.changes.map((c) => <li key={c}>{c}</li>)}</ul> : <p className="muted">No change from the current data.</p>)}
      </div>
    </div>
  );
}

function Compare({ label, before, after, info }: { label: string; before: ReactNode; after: ReactNode; info?: string }) {
  return (
    <tr>
      <td>{label}{info && <Info k={info} />}</td>
      <td>{before}</td>
      <td>{after}</td>
    </tr>
  );
}

function Scores({ ev }: { ev: Evaluation }) {
  const b = ev.before, a = ev.after;
  const tick = (x: boolean) => (x ? "✅ met" : "—");
  return (
    <>
      {ev.errors.length > 0 && <div className="alert error"><b>Errors (Apply blocked):</b><ul>{ev.errors.map((e) => <li key={e}>{e}</li>)}</ul></div>}
      {ev.warnings.length > 0 && <div className="alert warn"><b>Warnings:</b><ul>{ev.warnings.map((w) => <li key={w}>{w}</li>)}</ul></div>}
      {ev.timeline && ev.timeline.length > 0 && (
        <div className="alert warn">
          <b>When the changes can supply</b><Info k="lead_times" />
          <ul>
            {ev.timeline.map((t) => (
              <li key={`${t.step_code}-${t.material}-${t.site_id}`}>
                {t.site_id} for {t.material} ({t.step_code}): {t.kind}, about {t.months} months → from {t.available_from}
                <span className="small muted"> · {t.basis}</span>
              </li>
            ))}
          </ul>
          <span className="small">Scores below count these sites already, as EMA does; supply from them starts later.</span>
        </div>
      )}
      <table style={{ margin: "6px 0" }}>
        <thead><tr><th>Score</th><th>Current data</th><th>This draft</th></tr></thead>
        <tbody>
          <Compare label="Supply chain risk" info="supply_risk" before={<Badge level={b.sc_level} />} after={<Badge level={a.sc_level} />} />
          <Compare label="Final class" info="final_class" before={<Badge level={b.final_class} />} after={<Badge level={a.final_class} />} />
          <Compare label="Few sites" info="sc_c1" before={tick(b.sc_c1)} after={tick(a.sc_c1)} />
          <Compare label="All sites in one country" info="sc_c2" before={tick(b.sc_c2)} after={tick(a.sc_c2)} />
          <Compare label="High volume at one site" info="sc_c3" before={tick(b.sc_c3)} after={tick(a.sc_c3)} />
          <Compare label="Open vulnerability" info="sc_c4" before={tick(b.sc_c4)} after={tick(a.sc_c4)} />
          <Compare label="Limited (mitigated only)" info="limited" before={tick(b.limited)} after={tick(a.limited)} />
          <Compare label="Needs review" info="needs_review" before={b.needs_review ? "yes" : "no"} after={a.needs_review ? "yes" : "no"} />
        </tbody>
      </table>
      <div className="small"><b>Why (draft):</b> {a.sc_reason}</div>
      {a.reasons.length > 0 && <ul className="small" style={{ margin: "4px 0" }}>{a.reasons.map((r) => <li key={r}>{r}</li>)}</ul>}
      <div className="small"><b>Single points of failure in the draft</b><Info k="single_point" />: {ev.single_points.length ? ev.single_points.map((s) => `${s.site_id} ${s.name} (${s.country})`).join("; ") : "none"}</div>
    </>
  );
}

function DraftWhatIf({ chain }: { chain: Chain }) {
  const { datasetId, asOf } = useSettings();
  const sites = [...new Set(chain.links.map((l) => l.site_id))];
  const [site, setSite] = useState(sites[0]);
  const [months, setMonths] = useState(3);
  const [result, setResult] = useState<Schemas["WhatIfResponse"] | null>(null);
  async function run() {
    const r = await api.POST("/datasets/{dataset_id}/constructor/whatif", { params: { path: { dataset_id: datasetId }, query: { as_of: asOf } }, body: { chain, site_ids: [site], months } });
    setResult(r.data ?? null);
  }
  return (
    <>
      <div className="row">
        <label>Site stops<Info k="what_if" /><br />
          <select value={site} onChange={(e) => setSite(e.target.value)}>{sites.map((s) => <option key={s}>{s}</option>)}</select>
        </label>
        <label>for (months)<br /><input type="number" min={1} max={36} value={months} onChange={(e) => setMonths(Math.max(1, Number(e.target.value) || 1))} style={{ width: 70 }} /></label>
        <button onClick={run}>Run on the draft</button>
      </div>
      {result && (result.affected.length === 0
        ? <p className="muted">This site has no volume in the draft: nothing is lost.</p>
        : <DataTable info={{ "Gap (months)": "gap_months" }} rows={result.affected.map((x) => ({
            "Supply lost %": x.lost_share_pct, "Stock lasts (months)": x.cover_months === null ? "no data" : x.cover_months.toFixed(1),
            "Gap (months)": x.gap_months.toFixed(1), "Shortage expected": x.shortage_expected ? "⚠️ yes" : "no",
          }))} />)}
    </>
  );
}

"use client";
// The frame around every page (PLAN.md step 41). Supplier links (/supplier/...) open on their own,
// with no menu and no sign-in: the personal link is the supplier's key. Every other page first asks
// the visitor to sign in: as one of the fictional demo people, whose roles decide what they may
// change (step 52), or with "I'm here to test" (every role). No credentials in this demo.
import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { SearchProvider } from "@/components/Search";
import { Sidebar } from "@/components/Sidebar";
import { SubTabs } from "@/components/SubTabs";
import { TourProvider } from "@/components/Tour";
import { api, unwrap } from "@/lib/api";
import { useSettings } from "@/lib/settings";
import { useApi } from "@/lib/useApi";

export const SESSION_KEY = "spp-navigator-signed-in";
const TEST_USER = "Test user";

// mode: "test", or the signed-in person's ID. roles: what that person may do (all but Viewer for test).
type Session = { mode: string; name: string; roles: string[]; signOut: () => void };
const SessionContext = createContext<Session>({ mode: "", name: "", roles: [], signOut: () => {} });

export function useSession() {
  return useContext(SessionContext);
}

function Banner() {
  return (
    <div className="banner">
      <b>Fictional data. Not for regulatory use.</b> All companies, sites and figures are invented.
    </div>
  );
}

export function AppShell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const settings = useSettings();
  const [mode, setMode] = useState<string | null>(null); // null: not read yet

  useEffect(() => {
    try {
      setMode(window.localStorage.getItem(SESSION_KEY) ?? "");
    } catch {
      setMode(""); // storage blocked: ask every time
    }
  }, []);

  function signIn(as: string, name?: string) {
    try {
      window.localStorage.setItem(SESSION_KEY, as);
    } catch {
      // the session then lasts until the page is reloaded
    }
    if (name) settings.set({ user: name }); // a person's changes carry their own name
    else if (!settings.user) settings.set({ user: TEST_USER });
    setMode(as);
  }

  function signOut() {
    try {
      window.localStorage.removeItem(SESSION_KEY);
    } catch {
      // ignore
    }
    setMode("");
  }

  // Who the API sees; a person removed meanwhile (or another database) is signed out.
  const me = useApi(async () => (mode ? unwrap(await api.GET("/me")) : null), [mode]);
  useEffect(() => {
    if (me.error && mode && mode !== "test") signOut();
  }, [me.error]); // eslint-disable-line react-hooks/exhaustive-deps

  if (path.startsWith("/supplier/")) {
    return (
      <main className="supplier-main">
        <Banner />
        {children}
      </main>
    );
  }
  if (mode === null) return null; // a moment while the browser's memory is read: avoids a flash
  if (!mode) return <SignIn datasetId={settings.datasetId} onSignIn={signIn} />;
  const session = { mode, name: me.data?.name ?? settings.user, roles: me.data?.roles ?? [], signOut };
  return (
    <SessionContext.Provider value={session}>
      <TourProvider>
        <SearchProvider>
          <div className="shell">
            <Sidebar />
            <main>
              <Banner />
              <SubTabs />
              <div className="page">{children}</div>
            </main>
          </div>
        </SearchProvider>
      </TourProvider>
    </SessionContext.Provider>
  );
}

function SignIn({ datasetId, onSignIn }: { datasetId: number; onSignIn: (as: string, name?: string) => void }) {
  const people = useApi(async () => unwrap(await api.GET("/datasets/{dataset_id}/people", { params: { path: { dataset_id: datasetId } } })), [datasetId]);
  return (
    <main className="signin">
      <div className="signin-card panel" role="dialog" aria-labelledby="signin-title" aria-describedby="signin-text">
        <div className="brand">SPP Navigator</div>
        <h1 id="signin-title">Sign in</h1>
        <p id="signin-text">
          Shortage Prevention Plans for every prescription medicine, scored with EMA&apos;s rules. This demo runs on
          a fictional company; nothing here is real or for regulatory use.
        </p>
        <button className="signin-test" onClick={() => onSignIn("test")} autoFocus>
          I&apos;m here to test
        </button>
        <p className="small muted" style={{ margin: 0 }}>Every role, no account or password needed. You can rename yourself in the sidebar.</p>
        <hr />
        <h2 className="signin-sub">Or sign in as someone</h2>
        <p className="small muted" style={{ margin: 0 }}>Fictional people: each may change only what their role allows.</p>
        <ul className="signin-people" aria-label="Demo people">
          {people.error && <li className="small muted">The people list could not be loaded: {people.error}</li>}
          {people.data?.filter((p) => p.active).map((p) => (
            <li key={p.id}>
              <button className="secondary signin-person" onClick={() => onSignIn(String(p.id), p.name)} aria-label={`Sign in as ${p.name}, ${p.roles.join(" and ")}`}>
                <b>{p.name}</b>
                <span className="role-chips">{p.roles.map((r) => <span key={r} className="role-chip">{r}</span>)}</span>
              </button>
            </li>
          ))}
        </ul>
        <hr />
        <button className="secondary" disabled aria-describedby="sso-note">Sign in with your company account</button>
        <p id="sso-note" className="small muted" style={{ margin: 0 }}>
          Company sign-in (single sign-on, with roles from the company directory) is planned; it is not available in this demo.
        </p>
      </div>
    </main>
  );
}

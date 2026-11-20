"use client";
// The frame around every page (PLAN.md step 41). Supplier links (/supplier/...) open on their own,
// with no menu and no sign-in: the personal link is the supplier's key. Every other page first asks
// the visitor to sign in; in this demo that is the "I'm here to test" button, no credentials.
import { usePathname } from "next/navigation";
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { SearchProvider } from "@/components/Search";
import { Sidebar } from "@/components/Sidebar";
import { SubTabs } from "@/components/SubTabs";
import { TourProvider } from "@/components/Tour";
import { useSettings } from "@/lib/settings";

export const SESSION_KEY = "spp-navigator-signed-in";
const TEST_USER = "Test user";

type Session = { mode: string; signOut: () => void };
const SessionContext = createContext<Session>({ mode: "", signOut: () => {} });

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

  function signInForTesting() {
    try {
      window.localStorage.setItem(SESSION_KEY, "test");
    } catch {
      // the session then lasts until the page is reloaded
    }
    if (!settings.user) settings.set({ user: TEST_USER });
    setMode("test");
  }

  function signOut() {
    try {
      window.localStorage.removeItem(SESSION_KEY);
    } catch {
      // ignore
    }
    setMode("");
  }

  if (path.startsWith("/supplier/")) {
    return (
      <main className="supplier-main">
        <Banner />
        {children}
      </main>
    );
  }
  if (mode === null) return null; // a moment while the browser's memory is read: avoids a flash
  if (!mode) return <SignIn onTest={signInForTesting} />;
  return (
    <SessionContext.Provider value={{ mode, signOut }}>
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

function SignIn({ onTest }: { onTest: () => void }) {
  return (
    <main className="signin">
      <div className="signin-card panel" role="dialog" aria-labelledby="signin-title" aria-describedby="signin-text">
        <div className="brand">SPP Navigator</div>
        <h1 id="signin-title">Sign in</h1>
        <p id="signin-text">
          Shortage Prevention Plans for every prescription medicine, scored with EMA&apos;s rules. This demo runs on
          a fictional company; nothing here is real or for regulatory use.
        </p>
        <button className="signin-test" onClick={onTest} autoFocus>
          I&apos;m here to test
        </button>
        <p className="small muted" style={{ margin: 0 }}>No account or password needed. You can rename yourself in the sidebar.</p>
        <hr />
        <button className="secondary" disabled aria-describedby="sso-note">Sign in with your company account</button>
        <p id="sso-note" className="small muted" style={{ margin: 0 }}>
          Company sign-in comes with roles (planned, step 42); it is not available in this demo.
        </p>
      </div>
    </main>
  );
}

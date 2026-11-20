"use client";
// Settings shared by every page: which dataset, the assessment date, and who is working.
// Kept in the browser (localStorage) so a reload remembers them.
import { createContext, useContext, useEffect, useState, type ReactNode } from "react";

export const DEMO_AS_OF = "2026-11-19"; // the as-of date the Alpenrose answer key assumes

type Settings = {
  datasetId: number;
  asOf: string;
  user: string;
  role: string; // the role whose tasks "My tasks" shows; empty = all roles
  set: (patch: Partial<Omit<Settings, "set">>) => void;
};

const SettingsContext = createContext<Settings | null>(null);
const KEY = "spp-navigator-settings";

export function SettingsProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState({ datasetId: 1, asOf: DEMO_AS_OF, user: "", role: "" });
  useEffect(() => {
    try {
      const saved = window.localStorage.getItem(KEY);
      if (saved) setState((s) => ({ ...s, ...JSON.parse(saved) }));
    } catch {
      // private window or blocked storage: defaults are fine
    }
  }, []);
  const set = (patch: Partial<typeof state>) =>
    setState((s) => {
      const next = { ...s, ...patch };
      try {
        window.localStorage.setItem(KEY, JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  return <SettingsContext.Provider value={{ ...state, set }}>{children}</SettingsContext.Provider>;
}

export function useSettings(): Settings {
  const value = useContext(SettingsContext);
  if (!value) throw new Error("useSettings must be used inside SettingsProvider");
  return value;
}

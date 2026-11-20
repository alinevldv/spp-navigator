"use client";
// The texts behind the "i" icons, loaded once from the API (/explanations). The same texts
// appear in the Streamlit app; they live in spp_navigator/explanations.py.
import { createContext, useContext, type ReactNode } from "react";
import { api, unwrap, type Schemas } from "./api";
import { useApi } from "./useApi";

type Explanations = Record<string, Schemas["Explanation"]>;
const ExplanationsContext = createContext<Explanations>({});

export function ExplanationsProvider({ children }: { children: ReactNode }) {
  const { data } = useApi(async () => unwrap(await api.GET("/explanations")), []);
  return <ExplanationsContext.Provider value={data ?? {}}>{children}</ExplanationsContext.Provider>;
}

export function useExplanation(key: string) {
  return useContext(ExplanationsContext)[key];
}

/** All explanations (for the compendium page). */
export function useExplanations() {
  return useContext(ExplanationsContext);
}

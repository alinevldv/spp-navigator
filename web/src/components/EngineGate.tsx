"use client";
// GitHub Pages version only: while the Python engine starts in the visitor's browser, say so.
// Everywhere else the API is already running and the pages show at once.
import { useEffect, useState, type ReactNode } from "react";
import { IN_BROWSER, watchEngine, type EngineStatus } from "@/lib/engine";

export function EngineGate({ children }: { children: ReactNode }) {
  const [engine, setEngine] = useState<EngineStatus>({ state: "starting", text: "Starting" });
  useEffect(() => (IN_BROWSER ? watchEngine(setEngine) : undefined), []);
  if (!IN_BROWSER || engine.state === "ready") return children;
  return (
    <main className="signin">
      <div className="signin-card panel">
        <div className="brand">SPP Navigator</div>
        {engine.state === "failed" ? (
          <div role="alert">
            <h1>SPP Navigator could not start</h1>
            <p>It needs a recent version of Chrome, Edge, Firefox or Safari, and an internet connection the first time.</p>
            <p className="small muted">{engine.text}</p>
            <button onClick={() => window.location.reload()}>Try again</button>
          </div>
        ) : (
          <div role="status">
            <h1>Starting SPP Navigator</h1>
            <p>{engine.text}…</p>
            <progress aria-label="Starting" style={{ width: "100%" }} />
            <p className="small muted">
              The scoring engine runs in your own browser. The first visit downloads about 20 MB; later visits are
              quicker. What you change stays in this browser and is not sent anywhere.
            </p>
          </div>
        )}
      </div>
    </main>
  );
}

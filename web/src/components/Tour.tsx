"use client";
// The training tour (PLAN.md step 29): opens by itself the first time the app is opened, and again
// from "Take the tour" in the sidebar. A dimmed screen with a cut-out highlights one element per step.
import { usePathname, useRouter } from "next/navigation";
import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useRef, useState, type ReactNode } from "react";
import { TOUR_DONE_KEY, TOUR_STEPS } from "@/lib/tour";

const TourContext = createContext<{ start: () => void }>({ start: () => {} });

/** Start the tour from anywhere (the sidebar button). */
export function useTour() {
  return useContext(TourContext);
}

type Box = { top: number; left: number; width: number; height: number };
const CARD_W = 340;
const GAP = 12;

export function TourProvider({ children }: { children: ReactNode }) {
  const [index, setIndex] = useState<number | null>(null);

  useEffect(() => {
    // First visit: nothing stored yet. If the browser blocks storage, do not open it on every load.
    try {
      if (!window.localStorage.getItem(TOUR_DONE_KEY)) setIndex(0);
    } catch {
      // storage blocked: the tour stays available from the sidebar
    }
  }, []);

  const finish = useCallback(() => {
    setIndex(null);
    try {
      window.localStorage.setItem(TOUR_DONE_KEY, new Date().toISOString());
    } catch {
      // ignore
    }
  }, []);

  return (
    <TourContext.Provider value={{ start: () => setIndex(0) }}>
      {children}
      {index !== null && <TourStepView index={index} onIndex={setIndex} onClose={finish} />}
    </TourContext.Provider>
  );
}

function TourStepView({ index, onIndex, onClose }: { index: number; onIndex: (i: number) => void; onClose: () => void }) {
  const step = TOUR_STEPS[index];
  const last = index === TOUR_STEPS.length - 1;
  const router = useRouter();
  const path = usePathname();
  const [box, setBox] = useState<Box | null>(null);
  const [ready, setReady] = useState(false);
  const card = useRef<HTMLDivElement>(null);

  // Open the step's page, then wait (up to 1.5 s) for its element to appear before highlighting it.
  useEffect(() => {
    setReady(false);
    setBox(null);
    if (step.path && step.path !== path) {
      router.push(step.path);
      return; // runs again once the page has changed
    }
    if (!step.target) {
      setReady(true);
      return;
    }
    let tries = 0;
    const timer = window.setInterval(() => {
      const el = document.querySelector(step.target!);
      tries += 1;
      if (el || tries > 15) {
        window.clearInterval(timer);
        if (el) {
          el.scrollIntoView({ block: "nearest" });
          const r = el.getBoundingClientRect();
          setBox({ top: r.top, left: r.left, width: r.width, height: r.height });
        }
        setReady(true); // not found (an empty dataset, say): the step shows in the middle instead
      }
    }, 100);
    return () => window.clearInterval(timer);
  }, [index, path]); // eslint-disable-line react-hooks/exhaustive-deps

  // Follow the element when the window is resized.
  useEffect(() => {
    if (!step.target) return;
    const update = () => {
      const el = document.querySelector(step.target!);
      if (el) {
        const r = el.getBoundingClientRect();
        setBox({ top: r.top, left: r.left, width: r.width, height: r.height });
      }
    };
    window.addEventListener("resize", update);
    return () => window.removeEventListener("resize", update);
  }, [step.target]);

  // Keyboard: Escape closes, arrows move. Focus moves to the card so screen readers read the step.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
      if (e.key === "ArrowRight" && !last) onIndex(index + 1);
      if (e.key === "ArrowLeft" && index > 0) onIndex(index - 1);
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [index, last, onClose, onIndex]);
  useLayoutEffect(() => {
    if (ready) card.current?.focus();
  }, [ready, index]);

  const pad = 6;
  const hole = box && { top: box.top - pad, left: box.left - pad, width: box.width + 2 * pad, height: box.height + 2 * pad };
  return (
    <div className="tour" aria-live="polite">
      {hole ? <div className="tour-hole" style={hole} /> : <div className="tour-dim" />}
      {ready && (
        <div
          ref={card}
          className="tour-card"
          role="dialog"
          aria-modal="true"
          aria-labelledby="tour-title"
          aria-describedby="tour-text"
          tabIndex={-1}
          style={placeCard(hole)}
        >
          <div className="small muted">Step {index + 1} of {TOUR_STEPS.length}</div>
          <h2 id="tour-title">{step.title}</h2>
          <p id="tour-text">{step.text}</p>
          <div className="row" style={{ justifyContent: "space-between", alignItems: "center" }}>
            <button className="linklike" onClick={onClose}>{last ? "Close" : "Skip tour"}</button>
            <div className="row">
              {index > 0 && <button className="secondary" onClick={() => onIndex(index - 1)}>Back</button>}
              <button onClick={() => (last ? onClose() : onIndex(index + 1))}>{last ? "Finish" : "Next"}</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

/** Put the card beside the highlighted element: right, then below, then above, else in the middle. */
function placeCard(hole: Box | null): React.CSSProperties {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const centre = { top: Math.max(16, vh / 2 - 130), left: Math.max(16, vw / 2 - CARD_W / 2) };
  if (!hole) return centre;
  const clampTop = (t: number) => Math.max(16, Math.min(t, vh - 280));
  const clampLeft = (l: number) => Math.max(16, Math.min(l, vw - CARD_W - 16));
  if (hole.left + hole.width + GAP + CARD_W < vw - 16 && hole.width < vw / 2) {
    return { top: clampTop(hole.top), left: hole.left + hole.width + GAP };
  }
  if (hole.top + hole.height + GAP + 260 < vh) {
    return { top: hole.top + hole.height + GAP, left: clampLeft(hole.left) };
  }
  if (hole.top - GAP - 260 > 0) {
    return { bottom: vh - hole.top + GAP, left: clampLeft(hole.left) };
  }
  // A large element (a whole table): sit inside it, bottom right.
  return { top: clampTop(hole.top + hole.height - 280), left: clampLeft(hole.left + hole.width - CARD_W - 16) };
}

// The GitHub Pages version has no server: the same Python API runs in the visitor's browser, in a
// background worker (web/browser-engine/worker.mjs). engineFetch() looks like the browser's own
// fetch(), so the rest of the web app does not notice the difference.
export const IN_BROWSER = process.env.NEXT_PUBLIC_ENGINE === "browser";
export const BASE_PATH = process.env.NEXT_PUBLIC_BASE_PATH ?? "";

type Answer = { status: number; headers: [string, string][]; body: ArrayBuffer };
type Waiting = { resolve: (r: Response) => void; reject: (e: Error) => void };
export type EngineStatus = { state: "starting" | "ready" | "failed"; text: string };

let worker: Worker | null = null;
let nextId = 1;
const waiting = new Map<number, Waiting>();
const listeners = new Set<(s: EngineStatus) => void>();
let status: EngineStatus = { state: "starting", text: "Starting" };

function setStatus(next: EngineStatus) {
  status = next;
  listeners.forEach((tell) => tell(next));
}

function toResponse({ status, headers, body }: Answer): Response {
  return new Response(status === 204 || status === 304 ? null : body, { status, headers });
}

function engine(): Worker {
  if (worker) return worker;
  worker = new Worker(`${BASE_PATH}/engine/worker.mjs`, { type: "module" });
  worker.onmessage = ({ data }) => {
    if (data.type === "progress") setStatus({ state: "starting", text: data.text });
    else if (data.type === "ready") setStatus({ state: "ready", text: "" });
    else if (data.type === "failed") setStatus({ state: "failed", text: data.text });
    else if (data.type === "cleared") window.location.assign(`${BASE_PATH}/`);
    else if (data.type === "answer") {
      const call = waiting.get(data.id);
      waiting.delete(data.id);
      if (data.error) call?.reject(new Error(data.error));
      else call?.resolve(toResponse(data));
    }
  };
  worker.onerror = (e) => setStatus({ state: "failed", text: e.message || "The engine could not be loaded." });
  worker.postMessage({ type: "start", publicUrl: window.location.origin + BASE_PATH });
  return worker;
}

/** Start the engine (once) and hear how far it is. Returns the function that stops listening. */
export function watchEngine(tell: (s: EngineStatus) => void): () => void {
  engine();
  listeners.add(tell);
  tell(status);
  return () => listeners.delete(tell);
}

export async function engineFetch(input: RequestInfo | URL, init?: RequestInit): Promise<Response> {
  const request = new Request(input, init);
  const url = new URL(request.url);
  const body = await request.arrayBuffer();
  const id = nextId++;
  return new Promise((resolve, reject) => {
    waiting.set(id, { resolve, reject });
    const call = { type: "call", id, method: request.method, target: url.pathname + url.search, headers: [...request.headers], body };
    engine().postMessage(call, [body]);
  });
}

/** Delete the changes kept in this browser and reload with the original demo data. */
export function startOver() {
  engine().postMessage({ type: "start-over" });
}

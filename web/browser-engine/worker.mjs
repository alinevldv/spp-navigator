// The GitHub Pages version: runs SPP Navigator's Python API in the visitor's browser, in the
// background (a "web worker"), so the page stays responsive. scripts/build_browser_engine.py copies
// this file and everything it loads into web/public/engine.
//
// The database is a file kept in this browser only (IndexedDB). Tabs share it: each call first
// checks whether another tab saved something newer, and a lock lets one tab work on it at a time.
import { loadPyodide } from "./pyodide/pyodide.mjs";

const here = new URL("./", import.meta.url).href;
const DB_FILE = "/work/spp_navigator.sqlite";
const STORE = "database";

let python, callApi, reloadDatabase, savedAs;
let revision = null; // which saved state this tab's database file holds

const tell = (text) => postMessage({ type: "progress", text });

// --- the saved database --------------------------------------------------------------------------
const wait = (request) => new Promise((ok, fail) => { request.onsuccess = () => ok(request.result); request.onerror = () => fail(request.error); });

let opened;
async function store(mode) {
  opened ??= (() => {
    const r = indexedDB.open("spp-navigator", 1);
    r.onupgradeneeded = () => r.result.createObjectStore(STORE);
    return wait(r);
  })();
  return (await opened).transaction(STORE, mode).objectStore(STORE);
}

let canSave = true; // false in a private window that blocks storage: changes then last until reload
async function saved(key) {
  if (!canSave) return undefined;
  try {
    return await wait((await store("readonly")).get(key));
  } catch {
    canSave = false;
    return undefined;
  }
}

/** SQLite counts every saved change in bytes 24 to 27 of its file. */
function changeCount() {
  const file = python.FS.open(DB_FILE, "r");
  const bytes = new Uint8Array(4);
  python.FS.read(file, bytes, 0, 4, 24);
  python.FS.close(file);
  return new DataView(bytes.buffer).getUint32(0);
}

async function save() {
  revision = `${Date.now()}-${Math.random()}`;
  if (!canSave) return;
  try {
    const s = await store("readwrite");
    s.put(python.FS.readFile(DB_FILE), `${savedAs}:file`);
    await wait(s.put(revision, `${savedAs}:revision`));
  } catch {
    canSave = false;
  }
}

/** Take over a newer state saved by another tab. Returns whether there was one. */
async function catchUp() {
  const latest = await saved(`${savedAs}:revision`);
  if (latest === undefined || latest === revision) return false;
  const file = await saved(`${savedAs}:file`);
  if (!file) return false;
  python.FS.writeFile(DB_FILE, file);
  revision = latest;
  return true;
}

/** Remove databases saved by an older release of the site, whose tables or demo data differ. */
async function forgetOldReleases() {
  const s = await store("readwrite");
  for (const key of await wait(s.getAllKeys())) if (!String(key).startsWith(`${savedAs}:`)) s.delete(key);
}

const alone = (work) => (navigator.locks ? navigator.locks.request("spp-navigator-database", work) : work());

// --- start ---------------------------------------------------------------------------------------
async function start(publicUrl) {
  tell("Downloading the scoring engine");
  const manifest = await (await fetch(`${here}manifest.json`, { cache: "no-cache" })).json();
  savedAs = manifest.data_version;
  const [py, app] = await Promise.all([
    loadPyodide({ indexURL: `${here}pyodide/` }),
    fetch(`${here}${manifest.app}`).then((r) => r.arrayBuffer()),
  ]);
  python = py;
  await python.loadPackage(manifest.packages.map((f) => `${here}packages/${f}`), { messageCallback: () => {} });
  tell("Loading the fictional company");
  python.FS.mkdirTree("/work");
  python.unpackArchive(app, "zip", { extractDir: "/work" });
  await alone(async () => {
    await catchUp();
    const setup = python.runPython(`
import os, sys
sys.path[:0] = ["/work/src", "/work"]

def setup(public_url):
    os.environ.update(SPP_PUBLIC_URL=public_url, SPP_REQUIRE_SIGN_IN="true", SPP_SUPPLIER_TIMER="off")
    os.makedirs("/usr/share/fonts/truetype", exist_ok=True)
    os.symlink("/work/fonts", "/usr/share/fonts/truetype/dejavu")  # where the PDF export looks
    from api import browser
    app = browser.start("sqlite:////work/spp_navigator.sqlite")

    async def call(method, target, headers, body):
        status, out, content = await browser.call(app, method, target, [tuple(h) for h in headers.to_py()], body.to_bytes())
        return status, out, content

    return call, lambda: browser.reload_database(app)

setup`);
    [callApi, reloadDatabase] = setup(publicUrl);
    if (revision === null) await save(); // so every tab starts from the same demo data and people
  });
  if (canSave) await forgetOldReleases().catch(() => {});
}

// --- calls, one at a time ------------------------------------------------------------------------
async function answer({ id, method, target, headers, body }) {
  await ready;
  await alone(async () => {
    if (await catchUp()) reloadDatabase();
    const before = changeCount();
    const result = await callApi(method, target, headers, new Uint8Array(body ?? 0));
    const [status, out, content] = result.toJs();
    result.destroy();
    if (changeCount() !== before) await save(); // saved before the page hears "done"
    const bytes = content.slice();
    postMessage({ type: "answer", id, status, headers: out, body: bytes.buffer }, [bytes.buffer]);
  });
}

async function startOver() {
  await ready.catch(() => {});
  await alone(async () => {
    const s = await store("readwrite");
    await wait(s.clear());
  });
  postMessage({ type: "cleared" });
}

let ready;
let queue = Promise.resolve();
onmessage = ({ data }) => {
  if (data.type === "start") {
    ready = start(data.publicUrl);
    ready.then(() => postMessage({ type: "ready" }), (e) => postMessage({ type: "failed", text: String(e?.message ?? e) }));
  } else if (data.type === "call") {
    queue = queue.then(() => answer(data)).catch((e) => postMessage({ type: "answer", id: data.id, error: String(e?.message ?? e) }));
  } else if (data.type === "start-over") {
    queue = queue.then(startOver);
  }
};

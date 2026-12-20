// Serves the GitHub Pages build the way GitHub Pages does: under /<repository>, "/tasks" gives
// tasks.html, and an unknown address gives 404.html. For tests and for a look before publishing:
//   npm run build:pages && npm run serve:pages
import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const root = fileURLToPath(new URL("../.next-pages", import.meta.url));
const base = process.argv[2] ?? process.env.NEXT_PUBLIC_BASE_PATH ?? ""; // the same as when building
const port = Number(process.env.PORT ?? 3300);
const TYPES = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript", ".mjs": "text/javascript", ".css": "text/css",
  ".json": "application/json", ".wasm": "application/wasm", ".txt": "text/plain; charset=utf-8", ".zip": "application/zip",
};

const isFile = (path) => existsSync(path) && statSync(path).isFile();

createServer((request, response) => {
  const path = decodeURIComponent(new URL(request.url, "http://localhost").pathname);
  const inside = path.startsWith(`${base}/`) ? normalize(path.slice(base.length)) : null;
  const wanted = inside === null ? [] : [join(root, inside), join(root, `${inside}.html`), join(root, inside, "index.html")];
  const found = wanted.find((p) => p.startsWith(root) && isFile(p));
  const file = found ?? join(root, "404.html");
  response.writeHead(found ? 200 : 404, { "content-type": TYPES[extname(file)] ?? "application/octet-stream", "cache-control": "max-age=600" });
  createReadStream(file).pipe(response);
}).listen(port, "127.0.0.1", () => console.log(`http://localhost:${port}${base}/`));

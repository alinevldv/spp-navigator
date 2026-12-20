import type { NextConfig } from "next";

// The GitHub Pages version (npm run build:pages): fixed files only, under /<repository name>.
const pages: NextConfig = {
  output: "export",
  basePath: process.env.NEXT_PUBLIC_BASE_PATH ?? "",
};

// Everywhere else: a web server next to the API.
const server: NextConfig = {
  output: "standalone", // a self-contained server for container hosting
  // Hosted as one container (Dockerfile at the project root): the browser calls /api/... on the
  // site's own address and this server passes the call on to the API inside the container. Locally
  // the web app calls the API directly (NEXT_PUBLIC_API_URL), so these rules are simply unused.
  async rewrites() {
    const apiInside = process.env.SPP_API_INSIDE_URL ?? "http://127.0.0.1:8001";
    return [
      { source: "/api/:path*", destination: `${apiInside}/:path*` },
      { source: "/openapi.json", destination: `${apiInside}/openapi.json` }, // for the API docs at /api/docs
    ];
  },
  experimental: { proxyTimeout: 120_000 }, // building a whole SPP export can take a while on a small host
};

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The dev server writes to its own folder, so running a production build at the same time cannot
  // break the page you are looking at (it did once: the page showed without any styling).
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  ...(process.env.NEXT_PUBLIC_ENGINE === "browser" ? pages : server),
};

export default nextConfig;

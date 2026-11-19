import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  // The dev server writes to its own folder, so running a production build at the same time cannot
  // break the page you are looking at (it did once: the page showed without any styling).
  distDir: process.env.NEXT_DIST_DIR ?? ".next",
  output: "standalone", // a self-contained server for container hosting
};

export default nextConfig;

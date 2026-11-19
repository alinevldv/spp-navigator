import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  reactStrictMode: true,
  output: "standalone", // a self-contained server for container hosting
};

export default nextConfig;

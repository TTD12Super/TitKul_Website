import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  poweredByHeader: false,
  images: { unoptimized: true },
  async rewrites() {
    const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
    return [{ source: "/upload/:path*", destination: `${apiBase}/upload/:path*` }];
  },
};

export default nextConfig;

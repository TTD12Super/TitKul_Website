import type { NextConfig } from "next";

const nextConfig: NextConfig = {
  allowedDevOrigins: ["127.0.0.1"],
  poweredByHeader: false,
  images: { unoptimized: true },
  async rewrites() {
    const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
    return [
      { source: "/upload/:path*", destination: `${apiBase}/upload/:path*` },
      { source: "/public-media/guides/:slug/:filename", destination: `${apiBase}/api/public/guides/:slug/files/:filename` },
      { source: "/public-media/site-guides/:id", destination: `${apiBase}/api/public/site-guides/:id/file` },
      { source: "/api/public/:path*", destination: `${apiBase}/api/public/:path*` },
    ];
  },
};

export default nextConfig;

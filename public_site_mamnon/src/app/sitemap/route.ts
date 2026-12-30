import { SITE_CODE } from "@/lib/site";

const staticRoutes = ["/", "/tin-tuc", "/case-study", "/san-pham", "/video", "/huong-dan-su-dung", "/lien-he"];

function escapeXml(value: string) {
  return value.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;").replace(/'/g, "&apos;");
}

function resolvePublicOrigin(request: Request): string {
  const configured = process.env.PUBLIC_SITE_URL?.trim();
  if (configured) {
    try {
      const parsed = new URL(configured);
      if (parsed.protocol === "http:" || parsed.protocol === "https:") return parsed.origin;
    } catch {
      /* Fall back to forwarded headers or request URL */
    }
  }
  const forwardedHost = request.headers.get("x-forwarded-host")?.split(",")[0]?.trim();
  if (forwardedHost) {
    const proto = request.headers.get("x-forwarded-proto")?.split(",")[0]?.trim() || "https";
    return `${proto}://${forwardedHost}`;
  }
  return new URL(request.url).origin;
}

export async function GET(request: Request) {
  const origin = resolvePublicOrigin(request);
  const paths = new Set(staticRoutes);
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  await Promise.all([
    `${apiBase}/api/public/articles?type=tin-tuc&page=1&limit=60&lang=vi&site=${SITE_CODE}`,
    `${apiBase}/api/public/mamnon/case-studies?page=1&limit=60&lang=vi`,
  ].map(async (endpoint) => {
    try {
      const response = await fetch(endpoint, { cache: "no-store" });
      if (!response.ok) return;
      const data = await response.json() as { items?: Array<{ slug_vi?: string }> };
      for (const item of data.items ?? []) if (item.slug_vi) paths.add(`/${item.slug_vi}`);
    } catch { /* Keep the core routes when the API is offline. */ }
  }));
  const entries = [...paths].sort((a, b) => a.localeCompare(b, "en")).map((path) => `<url><loc>${escapeXml(new URL(path, origin).href)}</loc></url>`).join("");
  return new Response(`<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${entries}</urlset>`, {
    headers: { "Content-Type": "application/xml; charset=utf-8", "Cache-Control": "public, max-age=300" },
  });
}

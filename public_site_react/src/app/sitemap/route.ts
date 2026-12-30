const staticRoutes = ["/", "/trang-chu", "/san-pham", "/case-study", "/tin-tuc", "/du-an", "/dich-vu", "/tinh-nang-noi-bat", "/huong-dan-su-dung", "/video", "/gioi-thieu", "/van-ban-phap-ly", "/lien-he"];
const articleTypes = ["tin-tuc", "du-an", "dich-vu", "tinh-nang", "huong-dan", "case-study"];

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
  try {
    const products = await fetch(`${apiBase}/api/public/products?page=1&limit=60&lang=vi`, { cache: "no-store" }).then((response) => response.ok ? response.json() : null) as { items?: Array<{ slug_vi?: string }> } | null;
    for (const item of products?.items ?? []) if (item.slug_vi) paths.add(`/${item.slug_vi}`);
  } catch { /* Static route entries remain available when the API is offline. */ }
  await Promise.all(articleTypes.map(async (type) => {
    try {
      const response = await fetch(`${apiBase}/api/public/articles?type=${encodeURIComponent(type)}&page=1&limit=60&lang=vi`, { cache: "no-store" });
      if (!response.ok) return;
      const data = await response.json() as { items?: Array<{ slug_vi?: string }> };
      for (const item of data.items ?? []) if (item.slug_vi) paths.add(`/${item.slug_vi}`);
    } catch { /* Keep the core sitemap routes when a content collection is unavailable. */ }
  }));
  const entries = [...paths].sort((left, right) => left.localeCompare(right, "en")).map((path) => `<url><loc>${escapeXml(new URL(path, origin).href)}</loc></url>`).join("");
  return new Response(`<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">${entries}</urlset>`, {
    headers: { "Content-Type": "application/xml; charset=utf-8", "Cache-Control": "public, max-age=300" },
  });
}

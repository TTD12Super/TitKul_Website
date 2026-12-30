export function GET() {
  return new Response("User-agent: *\nDisallow: /cgi-bin/\nDisallow: /sota/", {
    headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "public, max-age=3600" },
  });
}

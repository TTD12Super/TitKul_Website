import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";

const FORWARDED_HEADER_NAMES = [
  "cf-connecting-ip",
  "x-forwarded-for",
  "x-real-ip",
  "x-forwarded-proto",
  "user-agent",
  "purpose",
  "sec-purpose",
  "x-purpose",
  "next-router-prefetch",
  "x-middleware-prefetch",
  "cookie",
] as const;

export async function POST(request: NextRequest): Promise<NextResponse> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const headers = new Headers({ "Content-Type": "application/json" });

  for (const name of FORWARDED_HEADER_NAMES) {
    const value = request.headers.get(name);
    if (value) headers.set(name, value);
  }
  if (!headers.has("x-forwarded-proto")) {
    headers.set("x-forwarded-proto", request.nextUrl.protocol.replace(":", ""));
  }

  let rawBody = "{}";
  try {
    const text = await request.text();
    if (text.trim()) rawBody = text;
  } catch {
    rawBody = "{}";
  }

  try {
    const upstream = await fetch(`${apiBase}/api/public/visit`, {
      method: "POST",
      headers,
      body: rawBody,
      cache: "no-store",
    });
    const payload = await upstream.json().catch(() => ({ success: false, tracked: false }));
    const response = NextResponse.json(payload, { status: upstream.status });
    response.headers.set("Cache-Control", "private, no-store");
    const setCookie = upstream.headers.get("set-cookie");
    if (setCookie) {
      response.headers.set("set-cookie", setCookie);
    }
    return response;
  } catch {
    return NextResponse.json(
      { success: false, tracked: false },
      { status: 202, headers: { "Cache-Control": "private, no-store" } },
    );
  }
}

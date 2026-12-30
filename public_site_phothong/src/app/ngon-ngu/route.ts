import type { NextRequest } from "next/server";
import { NextResponse } from "next/server";

const LANGUAGE_COOKIE = "titkul_lang";

function canonicalOrigin(request: NextRequest): string {
  const configuredOrigin = process.env.PUBLIC_SITE_URL;
  if (configuredOrigin) {
    try {
      const configured = new URL(configuredOrigin);
      if (configured.protocol === "http:" || configured.protocol === "https:") return configured.origin;
    } catch {
      // Invalid configuration falls back to the request origin.
    }
  }

  const host = request.headers.get("host") ?? request.nextUrl.host;
  const loopbackHost = /^(localhost|127\.0\.0\.1|\[::1\])(?::\d+)?$/i.test(host);
  return loopbackHost ? `${request.nextUrl.protocol}//${host}` : request.nextUrl.origin;
}

function returnTarget(request: NextRequest): URL {
  const origin = canonicalOrigin(request);
  const referer = request.headers.get("referer");
  if (referer) {
    try {
      const candidate = new URL(referer);
      if (candidate.origin === origin) return candidate;
    } catch {
      // Invalid referrers fall back to the public home page.
    }
  }
  return new URL("/", origin);
}

function changeLanguage(request: NextRequest): NextResponse {
  const requested = request.nextUrl.searchParams.get("lang");
  const language = requested === "en" ? "en" : "vi";
  const response = NextResponse.redirect(returnTarget(request), { status: 303 });
  response.cookies.set({
    name: LANGUAGE_COOKIE,
    value: language,
    httpOnly: true,
    sameSite: "lax",
    secure: request.nextUrl.protocol === "https:",
    path: "/",
    maxAge: 60 * 60 * 24 * 365,
  });
  response.headers.set("Cache-Control", "private, no-store");
  return response;
}

export function GET(request: NextRequest): NextResponse {
  return changeLanguage(request);
}

export function POST(request: NextRequest): NextResponse {
  return changeLanguage(request);
}

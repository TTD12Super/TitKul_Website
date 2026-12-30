import { afterEach, describe, expect, it, vi } from "vitest";
import { NextRequest } from "next/server";
import { POST } from "./route";

describe("POST /api/public/visit route proxy", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("forwards visitor IP, user-agent, cookie, and relays set-cookie from public_site_api", async () => {
    const fetchSpy = vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(
        JSON.stringify({
          success: true,
          tracked: true,
          counted_visit: true,
          session_id: "0123456789abcdef0123456789abcdef",
        }),
        {
          status: 200,
          headers: {
            "content-type": "application/json",
            "set-cookie": "titkul_sid=0123456789abcdef0123456789abcdef; HttpOnly; Path=/; SameSite=lax",
          },
        },
      ),
    );

    const req = new NextRequest("https://titkul.vn/api/public/visit", {
      method: "POST",
      headers: {
        "content-type": "application/json",
        "x-forwarded-for": "203.113.148.99",
        "user-agent": "Mozilla/5.0",
        cookie: "titkul_lang=vi",
      },
      body: JSON.stringify({ path: "/trang-chu" }),
    });

    const res = await POST(req);
    const body = await res.json();

    expect(res.status).toBe(200);
    expect(body.tracked).toBe(true);
    expect(res.headers.get("set-cookie")).toContain("titkul_sid=0123456789abcdef0123456789abcdef");

    expect(fetchSpy).toHaveBeenCalledTimes(1);
    const [, init] = fetchSpy.mock.calls[0];
    const sentHeaders = new Headers(init?.headers);
    expect(sentHeaders.get("x-forwarded-for")).toBe("203.113.148.99");
    expect(sentHeaders.get("x-forwarded-proto")).toBe("https");
    expect(sentHeaders.get("cookie")).toBe("titkul_lang=vi");
  });
});

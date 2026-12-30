import { afterEach, beforeEach, describe, expect, it } from "vitest";
import { NextRequest } from "next/server";
import { GET, POST } from "./route";

describe("language preference route", () => {
  const originalPublicSiteUrl = process.env.PUBLIC_SITE_URL;

  beforeEach(() => {
    delete process.env.PUBLIC_SITE_URL;
  });

  afterEach(() => {
    if (originalPublicSiteUrl === undefined) {
      delete process.env.PUBLIC_SITE_URL;
    } else {
      process.env.PUBLIC_SITE_URL = originalPublicSiteUrl;
    }
  });

  it("stores English and returns to a same-origin page", async () => {
    const request = new NextRequest("http://localhost:3001/ngon-ngu?lang=en", {
      headers: { referer: "http://localhost:3001/san-pham?detail=hdschool" },
    });
    const response = GET(request);
    expect(response.status).toBe(303);
    expect(response.headers.get("location")).toBe("http://localhost:3001/san-pham?detail=hdschool");
    expect(response.cookies.get("titkul_lang")?.value).toBe("en");
    expect(response.headers.get("cache-control")).toBe("private, no-store");
  });

  it("defaults invalid languages to Vietnamese and rejects external return targets", async () => {
    const request = new NextRequest("http://localhost:3001/ngon-ngu?lang=fr", {
      headers: { referer: "https://attacker.example/" },
    });
    const response = POST(request);
    expect(response.status).toBe(303);
    expect(response.headers.get("location")).toBe("http://localhost:3001/");
    expect(response.cookies.get("titkul_lang")?.value).toBe("vi");
  });
});

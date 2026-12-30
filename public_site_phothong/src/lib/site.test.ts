import { afterEach, describe, expect, it, vi } from "vitest";

// Multi-site publishing — Level 1 UNIT: this website only asks the API for its own posts.
describe("site identity & API requests", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    vi.unstubAllEnvs();
    vi.resetModules();
  });

  const okJson = (body: unknown) =>
    vi.fn(async (_input: RequestInfo | URL, _init?: RequestInit) => new Response(JSON.stringify(body), { status: 200, headers: { "Content-Type": "application/json" } }));

  it("UT-WEB-01 SITE_CODE matches this website", async () => {
    const { SITE_CODE, SITE_NAME } = await import("./site");
    expect(SITE_CODE).toBe("phothong");
    expect(SITE_NAME.length).toBeGreaterThan(0);
  });

  it("UT-WEB-02 PUBLIC_SITE_CODE env overrides the default", async () => {
    vi.stubEnv("PUBLIC_SITE_CODE", "main");
    const { SITE_CODE } = await import("./site");
    expect(SITE_CODE).toBe("main");
  });

  it("UT-WEB-03 getArticles sends site=phothong", async () => {
    const fetchMock = okJson({ items: [], total: 0, page: 1, limit: 6, type: "tin-tuc" });
    vi.stubGlobal("fetch", fetchMock);
    const { getArticles } = await import("./publicApi");
    await getArticles("tin-tuc", 2, 6, "vi");
    const url = new URL(String(fetchMock.mock.calls[0][0]));
    expect(url.pathname).toBe("/api/public/articles");
    expect(url.searchParams.get("site")).toBe("phothong");
    expect(url.searchParams.get("type")).toBe("tin-tuc");
    expect(url.searchParams.get("page")).toBe("2");
  });

  it("UT-WEB-04 getArticle (detail) sends site=phothong", async () => {
    const fetchMock = okJson({ item: {}, gallery: [], videos: [], stats: [], related: [] });
    vi.stubGlobal("fetch", fetchMock);
    const { getArticle } = await import("./publicApi");
    await getArticle("bai-viet-a", "case-study", "vi");
    const url = new URL(String(fetchMock.mock.calls[0][0]));
    expect(url.pathname).toBe("/api/public/articles/by-slug/bai-viet-a");
    expect(url.searchParams.get("site")).toBe("phothong");
  });

  it("UT-WEB-05 getHome sends site=phothong", async () => {
    const fetchMock = okJson({ view: "current", lang: "vi", products: [], articles: [] });
    vi.stubGlobal("fetch", fetchMock);
    const { getHome } = await import("./publicApi");
    await getHome("current", "vi");
    expect(new URL(String(fetchMock.mock.calls[0][0])).searchParams.get("site")).toBe("phothong");
  });

  it("UT-WEB-06 API error is surfaced, not swallowed", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => new Response("{}", { status: 503 })));
    const { getArticles } = await import("./publicApi");
    await expect(getArticles("tin-tuc")).rejects.toThrow("503");
  });
});

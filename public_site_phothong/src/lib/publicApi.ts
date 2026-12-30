import type { PublicLanguage } from "@/lib/language";
import { SITE_CODE } from "./site";

export type PublicProduct = {
  id: number;
  title: string;
  slug_vi: string;
  slug_en?: string;
  summary?: string;
  body?: string;
  photo?: string;
  price?: number;
  sale_price?: number;
  code?: string;
  featured?: number | boolean;
  created_at?: string | number;
};

export type PublicProductGalleryItem = {
  photo?: string;
  title?: string;
  link_video?: string;
  taptin?: string;
};

export type PublicProductDetail = {
  item: PublicProduct;
  gallery: PublicProductGalleryItem[];
  videos: Array<{ title?: string; link_video?: string }>;
  detail_content?: {
    capabilities?: Array<{ id: number; title?: string; description?: string; photo?: string }>;
    highlights?: Array<{ id: number; title?: string; photo?: string }>;
    benefits?: Array<{ id: number; title?: string; description?: string; photo?: string }>;
    guides?: Array<{ id: number; title?: string; slug_vi?: string; photo?: string }>;
  };
};

export type PublicArticle = {
  id: number;
  id_list?: number;
  type: string;
  title: string;
  slug_vi: string;
  summary?: string;
  body?: string;
  photo?: string;
  created_at?: number | string;
  address?: string;
  occupation?: string;
  link?: string;
};

export type PublicArticleGalleryItem = {
  photo?: string;
  title?: string;
  link_video?: string;
  taptin?: string;
  val?: string;
  file_available?: boolean;
};

export type PublicArticleDetail = {
  item: PublicArticle;
  gallery: PublicArticleGalleryItem[];
  videos: PublicArticleGalleryItem[];
  stats: Array<{ title?: string; link_video?: string }>;
  quote?: { title?: string; link_video?: string } | null;
  related: PublicArticle[];
};

export type PublicVideo = { title: string; video: string; photo?: string; featured?: boolean };
export type PublicStaticPage = { item: { id?: number; type: string; title?: string; summary?: string; body?: string; photo?: string; options?: string } };

export type PublicHome = {
  view: "landing" | "current";
  lang: "vi" | "en";
  products: PublicProduct[];
  articles: PublicArticle[];
};

export type PublicSiteConfig = {
  recaptcha_active?: boolean;
  recaptcha_site_key?: string;
  hotline?: string;
  zalo?: string;
};

export type PublicContactRequest = {
  ten: string;
  dienthoai: string;
  email: string;
  diachi: string;
  tieude: string;
  noidung: string;
  linhvuc: string[];
  captcha_token?: string;
};

export type PublicRegistrationRequest = {
  website?: string;
  donvi: string;
  daidien: string;
  chucvu?: string;
  diachi?: string;
  dienthoai: string;
  email?: string;
  soluong_hocsinh?: string;
  soluong_canbo?: string;
  soluong_camera?: string;
  soluong_coso?: string;
  dichvu: string[];
  dichvu_khac?: string;
  hinhthuc: string[];
  ghichu?: string;
};

export type PublicTrainingRequest = {
  website?: string;
  donvi: string;
  daidien: string;
  chucvu: string;
  diachi?: string;
  dienthoai: string;
  soluong_hocsinh: string;
  soluong_canbo: string;
  dichvu: string[];
  thoigian_taphuan: string;
  ghichu?: string;
};

export type PublicSubmissionResult = { success: boolean; message: string };
export type PublicVisitResult = {
  success: boolean;
  tracked: boolean;
  counted_visit?: boolean;
  session_id?: string;
};

function clientApiBase(): string {
  if (typeof window === "undefined") {
    return process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  }
  return process.env.NEXT_PUBLIC_SITE_API_URL ?? "";
}

export async function getHome(view: PublicHome["view"], lang: PublicLanguage = "vi"): Promise<PublicHome> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const response = await fetch(`${apiBase}/api/public/home?view=${view}&lang=${lang}&site=${SITE_CODE}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<PublicHome>;
}

export async function getProducts(page = 1, limit = 60, lang: PublicLanguage = "vi"): Promise<{ items: PublicProduct[]; total: number }> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const response = await fetch(`${apiBase}/api/public/products?page=${page}&limit=${limit}&lang=${lang}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<{ items: PublicProduct[]; total: number }>;
}

export async function getProductDetail(slug: string, lang: PublicLanguage = "vi"): Promise<PublicProductDetail> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const response = await fetch(`${apiBase}/api/public/products/by-slug/${encodeURIComponent(slug)}?lang=${lang}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<PublicProductDetail>;
}

export async function getPhothongCaseStudies(page = 1, limit = 6, lang: PublicLanguage = "vi"): Promise<{ items: PublicArticle[]; total: number; page: number; limit: number; type: string }> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const query = new URLSearchParams({ page: String(page), limit: String(limit), lang });
  const response = await fetch(`${apiBase}/api/public/phothong/case-studies?${query}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<{ items: PublicArticle[]; total: number; page: number; limit: number; type: string }>;
}

export async function getPhothongCaseStudy(slug: string, lang: PublicLanguage = "vi"): Promise<PublicArticleDetail> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const query = new URLSearchParams({ lang });
  const response = await fetch(`${apiBase}/api/public/phothong/case-studies/by-slug/${encodeURIComponent(slug)}?${query}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<PublicArticleDetail>;
}

export async function getArticles(type: string, page = 1, limit = 6, lang: PublicLanguage = "vi"): Promise<{ items: PublicArticle[]; total: number; page: number; limit: number; type: string }> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const query = new URLSearchParams({ type, page: String(page), limit: String(limit), lang, site: SITE_CODE });
  const response = await fetch(`${apiBase}/api/public/articles?${query}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<{ items: PublicArticle[]; total: number; page: number; limit: number; type: string }>;
}

export async function getArticle(slug: string, type: string, lang: PublicLanguage = "vi"): Promise<PublicArticleDetail> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const query = new URLSearchParams({ type, lang, site: SITE_CODE });
  const response = await fetch(`${apiBase}/api/public/articles/by-slug/${encodeURIComponent(slug)}?${query}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<PublicArticleDetail>;
}

export async function getVideos(page = 1, limit = 10, lang: PublicLanguage = "vi"): Promise<{ items: PublicVideo[]; total: number; page: number; limit: number }> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const response = await fetch(`${apiBase}/api/public/videos?page=${page}&limit=${limit}&lang=${lang}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<{ items: PublicVideo[]; total: number; page: number; limit: number }>;
}

export async function searchPublicSite(q: string, page = 1, lang: PublicLanguage = "vi"): Promise<{ items: PublicProduct[]; total: number; page: number; query: string }> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const query = new URLSearchParams({ q, page: String(page), lang });
  const response = await fetch(`${apiBase}/api/public/search?${query}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<{ items: PublicProduct[]; total: number; page: number; query: string }>;
}

export async function getStaticPage(type: string, lang: PublicLanguage = "vi"): Promise<PublicStaticPage> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const response = await fetch(`${apiBase}/api/public/pages/${encodeURIComponent(type)}?lang=${lang}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<PublicStaticPage>;
}

export async function getPublicSiteConfig(): Promise<PublicSiteConfig> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const response = await fetch(`${apiBase}/api/public/config`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  return response.json() as Promise<PublicSiteConfig>;
}

export async function submitPublicContact(payload: PublicContactRequest): Promise<void> {
  const apiBase = clientApiBase();
  const response = await fetch(`${apiBase}/api/public/contact`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({})) as { detail?: string };
    throw new Error(body.detail ?? "Không thể gửi yêu cầu lúc này. Vui lòng thử lại sau.");
  }
}

async function postPublicSubmission(path: string, payload: PublicRegistrationRequest | PublicTrainingRequest): Promise<PublicSubmissionResult> {
  const apiBase = clientApiBase();
  const response = await fetch(`${apiBase}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  const result = await response.json().catch(() => ({})) as Partial<PublicSubmissionResult> & { detail?: string };
  if (!response.ok || !result.success) {
    throw new Error(result.message ?? result.detail ?? "Không thể gửi phiếu lúc này. Vui lòng thử lại sau.");
  }
  return { success: true, message: result.message ?? "Đã gửi thông tin." };
}

export async function trackPublicVisit(payload: { session_id?: string; path?: string } = {}): Promise<PublicVisitResult | null> {
  const apiBase = clientApiBase();
  try {
    const response = await fetch(`${apiBase}/api/public/visit`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      credentials: "same-origin",
      keepalive: true,
      body: JSON.stringify(payload),
    });
    if (!response.ok) return null;
    return (await response.json()) as PublicVisitResult;
  } catch {
    return null;
  }
}

export function submitPublicRegistration(payload: PublicRegistrationRequest): Promise<PublicSubmissionResult> {
  return postPublicSubmission("/api/public/registration", payload);
}

export function submitPublicTraining(payload: PublicTrainingRequest): Promise<PublicSubmissionResult> {
  return postPublicSubmission("/api/public/training-registration", payload);
}

export function mediaUrl(path?: string): string {
  if (!path) return "/assets/images/titkul/titkul-company-logo.png";
  if (/^(https?:)?\/\//i.test(path) || path.startsWith("data:")) return path;
  return path.startsWith("/") ? path : `/${path}`;
}

export type SiteGuide = {
  id: number;
  title: string;
  summary?: string;
  photo?: string;
  product: "website" | "miniapp" | "h2school" | "hdschool";
  audience: string;
  href: string;
  format: string;
};

/** HDSD managed in Sota for this website only (`guide-main` / `guide-mamnon` / `guide-phothong`). */
export async function getSiteGuides(lang: PublicLanguage = "vi"): Promise<SiteGuide[]> {
  const apiBase = process.env.PUBLIC_SITE_API_URL ?? "http://127.0.0.1:8102";
  const query = new URLSearchParams({ site: SITE_CODE, lang });
  const response = await fetch(`${apiBase}/api/public/site-guides?${query}`, { cache: "no-store" });
  if (!response.ok) throw new Error(`Public website API returned ${response.status}`);
  const data = (await response.json()) as { items?: SiteGuide[] };
  return data.items ?? [];
}

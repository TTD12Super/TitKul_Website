import {
  getArticle,
  getArticles,
  getProductDetail,
  getProducts,
  getSiteGuides,
  type PublicArticle,
  type PublicArticleDetail,
} from "@/lib/publicApi";
import type { PublicLanguage } from "@/lib/language";
import { cleanProductText, productDetailCopy, productKeyFor } from "@/lib/productCatalog";
import {
  classifyGuideAudience,
  classifyGuideProduct,
  isNonPreschoolLevelText,
  shouldDisplayGuideResource,
  type GuideProductKey,
} from "@/lib/guideClassification";
import type { GuideResource } from "@/components/GuideLibraryPage";

const PRODUCT_ORDER = ["website", "miniapp"] as const;

function normalizeVi(value: string): string {
  return value
    .toLocaleLowerCase("vi-VN")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d");
}

function publicGuideFileUrl(slug: string, value: string): string {
  const filename = value.replace(/\\/g, "/").split("/").pop() ?? value;
  return `/public-media/guides/${encodeURIComponent(slug)}/${encodeURIComponent(filename)}`;
}

function fileFormat(value: string, video: boolean): string {
  if (video) return "Video";
  const ext = value.split("?")[0].split(".").pop()?.toLocaleLowerCase("en-US");
  if (ext === "pdf") return "PDF";
  if (ext === "doc" || ext === "docx") return "Word";
  return "Tài liệu";
}

function extractArticleGuideResources(article: PublicArticle, detail: PublicArticleDetail): GuideResource[] {
  if (isNonPreschoolLevelText(`${article.title} ${article.slug_vi ?? ""}`)) return [];
  const list: GuideResource[] = [];
  for (const att of detail.gallery ?? []) {
    const title = cleanProductText(att.title) || "Tài liệu hướng dẫn";
    const file = att.taptin?.trim() ?? "";
    const video = att.link_video?.trim() ?? "";
    if (!file && !video) continue;
    const product =
      classifyGuideProduct(`${title} ${file}`) ??
      classifyGuideProduct(`${article.title} ${article.slug_vi ?? ""}`);
    if (!product) continue;
    list.push({
      product,
      audience: classifyGuideAudience(`${article.title} ${article.slug_vi ?? ""} ${title} ${file}`),
      title,
      href: video || publicGuideFileUrl(article.slug_vi ?? "", file),
      format: fileFormat(file || video, Boolean(video)),
      available: video ? true : att.file_available ?? true,
    });
  }
  return list;
}

export async function loadVerifiedPreschoolGuides(language: PublicLanguage = "vi"): Promise<GuideResource[]> {
  let apiList: GuideResource[] = [];
  try {
    const articles = await getArticles("huong-dan", 1, 40, language);
    const details = await Promise.all(
      articles.items.map(async (art) => {
        if (!art.slug_vi) return null;
        try {
          return { art, detail: await getArticle(art.slug_vi, "huong-dan", language) };
        } catch {
          return null;
        }
      })
    );
    apiList = details.flatMap((d) => (d ? extractArticleGuideResources(d.art, d.detail) : []));
  } catch {
    apiList = [];
  }

  let productVideos: GuideResource[] = [];
  try {
    const products = await getProducts(1, 30, language);
    const details = await Promise.all(
      products.items.map(async (p) => {
        const key = productKeyFor(`${p.title} ${p.slug_vi}`);
        if (!key || !p.slug_vi) return null;
        try {
          return { key, detail: await getProductDetail(p.slug_vi, language) };
        } catch {
          return null;
        }
      })
    );
    productVideos = details.flatMap((entry) => {
      if (!entry) return [];
      return entry.detail.videos.flatMap((v) => {
        const title = cleanProductText(v.title);
        const norm = normalizeVi(title);
        const href = v.link_video?.trim() ?? "";
        if (!href || (!norm.includes("hdsd") && !norm.includes("huong dan"))) return [];
        return [
          {
            product: entry.key as GuideProductKey,
            audience: classifyGuideAudience(title),
            title: title || "Video hướng dẫn sử dụng",
            href,
            format: "Video",
          },
        ];
      });
    });
  } catch {
    productVideos = [];
  }

  const catalogList: GuideResource[] = [];
  // HDSD list now lives in Sota (guide-mamnon); the hard-coded catalog is no longer merged.
  const HDSD_MANAGED_IN_SOTA: boolean = true;
  for (const product of HDSD_MANAGED_IN_SOTA ? [] : PRODUCT_ORDER) {
    for (const res of productDetailCopy[product]?.resources ?? []) {
      catalogList.push({
        product,
        audience: classifyGuideAudience(`${res.typeLabel} ${res.title}`),
        title: res.title,
        href: res.url,
        format: res.kind === "video" ? "Video" : res.kind === "word" ? "Word" : "PDF",
      });
    }
  }

  const merged = [...apiList, ...productVideos, ...catalogList].filter(shouldDisplayGuideResource);
  let sotaGuides: GuideResource[] = [];
  try {
    sotaGuides = (await getSiteGuides(language)).map((g) => ({
      product: g.product as GuideProductKey,
      audience: g.audience || "Tài liệu chung",
      title: g.title,
      href: g.href,
      format: g.format,
    }));
  } catch {
    sotaGuides = [];
  }
  merged.unshift(...sotaGuides);
  // Prioritize Mầm non & Phụ huynh / Giáo viên guides at the top for TITKUL Mầm non!
  merged.sort((a, b) => {
    const aMamnon = normalizeVi(`${a.title} ${a.audience}`).includes("mam non") ? 0 : 1;
    const bMamnon = normalizeVi(`${b.title} ${b.audience}`).includes("mam non") ? 0 : 1;
    return aMamnon - bMamnon;
  });

  const unique = new Map<string, GuideResource>();
  for (const item of merged) {
    const k = `${item.product}|${item.audience}|${item.href}`;
    if (!unique.has(k)) unique.set(k, item);
  }
  return [...unique.values()];
}

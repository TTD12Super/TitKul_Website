import React from "react";
import { SafeImage } from "./SafeImage";
import { getArticle, getArticles, getProductDetail, getProducts } from "@/lib/publicApi";
import type { PublicArticle, PublicArticleDetail, SiteGuide } from "@/lib/publicApi";
import type { PublicLanguage } from "@/lib/language";
import { cleanProductText, productDetailCopy, productKeyFor, productPresets } from "@/lib/productCatalog";
import {
  classifyGuideAudience,
  classifyGuideProduct,
  isNonPreschoolLevelText,
  shouldDisplayGuideResource,
  type GuideProductKey,
} from "@/lib/guideClassification";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";
import { PreschoolOwlGuideSection } from "@/components/preschool/sections/PreschoolOwlGuideSection";

const HDSD_MANAGED_IN_SOTA: boolean = true;

export type GuideResource = {
  product: GuideProductKey;
  audience: string;
  title: string;
  href: string;
  format: string;
  available?: boolean;
};

const productOrder = ["website", "miniapp"] as const;

const productNames: Record<GuideProductKey, string> = {
  website: "Website Quản Lý Trường Học",
  hdschool: "HDSchool",
  h2school: "H2School",
  miniapp: "Zalo MiniApp",
};

export type { GuideProductKey } from "@/lib/guideClassification";

function normalized(value: string): string {
  return value.toLocaleLowerCase("vi-VN").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
}

function publicGuideFileUrl(slug: string, value: string): string {
  const filename = value.replace(/\\/g, "/").split("/").pop() ?? value;
  return `/public-media/guides/${encodeURIComponent(slug)}/${encodeURIComponent(filename)}`;
}

function fileFormat(value: string, video: boolean): string {
  if (video) return "Video";
  const extension = value.split("?")[0].split(".").pop()?.toLocaleLowerCase("en-US");
  if (extension === "pdf") return "PDF";
  if (extension === "doc" || extension === "docx") return "Word";
  return "Tài liệu";
}

function articleResources(article: PublicArticle, detail: PublicArticleDetail): GuideResource[] {
  if (isNonPreschoolLevelText(`${article.title} ${article.slug_vi ?? ""}`)) return [];
  const resources: GuideResource[] = [];
  for (const attachment of detail.gallery ?? []) {
    const title = cleanProductText(attachment.title) || "Tài liệu hướng dẫn";
    const file = attachment.taptin?.trim() ?? "";
    const video = attachment.link_video?.trim() ?? "";
    if (!file && !video) continue;

    const product =
      classifyGuideProduct(`${title} ${file}`) ??
      classifyGuideProduct(`${article.title} ${article.slug_vi ?? ""}`);
    if (!product) continue;
    resources.push({
      product,
      audience: classifyGuideAudience(`${article.title} ${article.slug_vi ?? ""} ${title} ${file}`),
      title,
      href: video || publicGuideFileUrl(article.slug_vi ?? "", file),
      format: fileFormat(file || video, Boolean(video)),
      available: video ? true : attachment.file_available ?? true,
    });
  }
  return resources;
}

export async function apiGuideResources(language: PublicLanguage): Promise<GuideResource[]> {
  let list: Awaited<ReturnType<typeof getArticles>>;
  try {
    list = await getArticles("huong-dan", 1, 60, language);
  } catch {
    return [];
  }

  const details = await Promise.all(
    list.items.map(async (article) => {
      if (!article.slug_vi) return null;
      try {
        return { article, detail: await getArticle(article.slug_vi, "huong-dan", language) };
      } catch {
        return null;
      }
    })
  );
  const articleItems = details.flatMap((entry) =>
    entry ? articleResources(entry.article, entry.detail) : []
  );
  const productItems = await productVideoResources(language);
  return [...articleItems, ...productItems];
}

async function productVideoResources(language: PublicLanguage): Promise<GuideResource[]> {
  let products: Awaited<ReturnType<typeof getProducts>>;
  try {
    products = await getProducts(1, 60, language);
  } catch {
    return [];
  }

  const details = await Promise.all(
    products.items.map(async (product) => {
      const productKey = productKeyFor(`${product.title} ${product.slug_vi}`);
      if (!productKey || !product.slug_vi) return null;
      try {
        return { productKey, detail: await getProductDetail(product.slug_vi, language) };
      } catch {
        return null;
      }
    })
  );

  return details.flatMap((entry) => {
    if (!entry) return [];
    return entry.detail.videos.flatMap((video) => {
      const title = cleanProductText(video.title);
      const normalizedTitle = normalized(title);
      const href = video.link_video?.trim() ?? "";
      if (!href || (!normalizedTitle.includes("hdsd") && !normalizedTitle.includes("huong dan"))) return [];
      return [
        {
          product: entry.productKey as GuideProductKey,
          audience: classifyGuideAudience(title),
          title: title || "Video hướng dẫn sử dụng",
          href,
          format: "Video",
        },
      ];
    });
  });
}

function catalogResources(): GuideResource[] {
  // HDSD list now lives in Sota (guide-* collections, imported by sota_api/scripts/import_hardcoded_guides.py).
  if (HDSD_MANAGED_IN_SOTA) return [];
  const resources: GuideResource[] = [];
  for (const product of productOrder) {
    const entries = productDetailCopy[product]?.resources ?? [];
    for (const resource of entries) {
      resources.push({
        product,
        audience: classifyGuideAudience(`${resource.typeLabel} ${resource.title}`),
        title: resource.title,
        href: resource.url,
        format: resource.kind === "video" ? "Video" : resource.kind === "word" ? "Word" : "PDF",
      });
    }
  }
  return resources;
}

function allGuideResources(apiResources: GuideResource[]): GuideResource[] {
  const resources = [...apiResources, ...catalogResources()].filter(shouldDisplayGuideResource);
  const unique = new Map<string, GuideResource>();
  for (const resource of resources) {
    const key = `${resource.product}|${resource.audience}|${resource.href}`;
    if (!unique.has(key)) unique.set(key, resource);
  }
  return [...unique.values()];
}

function productImage(product: GuideProductKey): string {
  return (
    productPresets.find((item) => item.key === product)?.images[0] ??
    "/assets/images/titkul/practical/school-solution-demo.png"
  );
}

export function siteGuidesToResources(guides: SiteGuide[]): GuideResource[] {
  return guides.map((guide) => ({
    product: guide.product,
    audience: guide.audience || "Tài liệu chung",
    title: guide.title,
    href: guide.href,
    format: guide.format,
  }));
}

const groupOrder: GuideProductKey[] = ["website", "miniapp", "h2school"];

export function GuideLibraryPage({ apiResources, siteGuides = [] }: { apiResources: GuideResource[]; siteGuides?: SiteGuide[] }) {
  const merged = new Map<string, GuideResource>();
  for (const resource of [
    ...siteGuidesToResources(siteGuides),
    ...allGuideResources(apiResources).filter((r) => r.available !== false),
  ]) {
    const key = `${resource.product}|${resource.audience}|${resource.href}`;
    if (!merged.has(key)) merged.set(key, resource);
  }
  const resources = [...merged.values()];
  const groups = groupOrder
    .map((product) => ({
      product,
      resources: resources.filter((resource) => resource.product === product),
    }))
    .filter((group) => group.resources.length > 0);

  return (
    <div className="pk-world min-h-screen">
      <SceneSection bgKey="bg01_sky_hero" className="pb-14">
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-8">
          <div className="pk-cloud-card mx-auto max-w-4xl p-6 sm:p-9 text-center space-y-4">
            <AnimatedMascot id="owl" size={96} label="Cú mèo thông thái quản thư" />
            <span className="inline-block rounded-full bg-[#eae0ff] px-4 py-1 text-xs font-extrabold text-[#4c2889]">
              🦉 Thư viện học tập của Cú Mèo · HDSD TITKUL
            </span>
            <h1 className="pk-sticker-title pk-h1-hero">
              Hướng dẫn <span className="text-[#1267cc]">sử dụng</span> dễ hiểu
            </h1>
            <p className="pk-body-lead mx-auto max-w-2xl font-semibold text-[#2e5370]">
              Tra cứu nhanh tài liệu PDF và Video thao tác thực tế dành cho Ban Giám Hiệu, cô giáo mầm non và phụ huynh học sinh.
            </p>
            {groups.length > 0 && (
              <nav aria-label="Chọn kệ sách sản phẩm" className="flex flex-wrap justify-center gap-3 pt-1">
                {groups.map(({ product }) => (
                  <PlayfulButton
                    key={product}
                    href={`#guide-${product}`}
                    variant="sticker"
                    size="sm"
                    icon="book"
                  >
                    {productNames[product]}
                  </PlayfulButton>
                ))}
              </nav>
            )}
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />

      <SceneSection bgKey="bg06_underground_discovery" className="py-16 sm:py-24">
        <main data-view="guide-library" className="mx-auto max-w-7xl px-4 sm:px-6 space-y-14">
          {/* Interactive Search & Bookmark Filter Shelf */}
          <PreschoolOwlGuideSection resources={resources} showFullLibraryLink={false} />

          {/* Detailed Bookshelves Anchored by Product (`#guide-website`, `#guide-miniapp`) */}
          {groups.map(({ product, resources: productResources }, index) => {
            const audiences = [...new Set(productResources.map((r) => r.audience))];
            return (
              <section key={product} id={`guide-${product}`} className="pk-wood-frame scroll-mt-28">
                <div className="pk-wood-frame__paper p-6 sm:p-8 space-y-6">
                  <header className="flex flex-col sm:flex-row sm:items-center gap-5 border-b-2 border-dashed border-[#e5cca0] pb-5">
                    <div className="flex h-24 w-36 shrink-0 items-center justify-center overflow-hidden rounded-2xl border-2 border-[#ebd09c] bg-white p-2">
                      <SafeImage
                        src={productImage(product)}
                        alt={productNames[product]}
                        className="h-full w-full object-contain rounded-xl"
                        loading="lazy"
                      />
                    </div>
                    <div>
                      <span className="inline-block rounded-full bg-[#ffe89e] px-3 py-0.5 text-xs font-extrabold text-[#7d491b]">
                        Kệ sách 0{index + 1}
                      </span>
                      <h2 className="pk-display mt-1 text-2xl sm:text-3xl font-extrabold text-[#183b56]">
                        {productNames[product]}
                      </h2>
                      <p className="text-sm font-semibold text-[#2e5370]">
                        Tài liệu chính thức phân theo từng nhóm người sử dụng.
                      </p>
                    </div>
                  </header>

                  <div className="grid gap-6 lg:grid-cols-2">
                    {audiences.map((audience) => (
                      <div
                        key={audience}
                        className="rounded-2xl border-2 border-[#ecd4a6] bg-white p-5 space-y-3"
                      >
                        <h3 className="pk-display text-lg font-extrabold text-[#183b56] flex items-center gap-2">
                          <span className="h-2.5 w-2.5 rounded-full bg-[#ff9b35]" aria-hidden="true" />
                          {audience}
                        </h3>
                        <div className="space-y-2.5">
                          {productResources
                            .filter((r) => r.audience === audience)
                            .map((res) => (
                              <a
                                key={`${res.href}-${res.title}`}
                                href={res.href}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="group flex items-center justify-between gap-3 rounded-xl border border-[#e3eef7] bg-[#f7fcff] p-3.5 hover:border-[#209cee]"
                              >
                                <span className="flex items-center gap-3 min-w-0">
                                  <span className="rounded-lg bg-[#209cee] px-2.5 py-1 text-[11px] font-extrabold text-white shrink-0">
                                    {res.format}
                                  </span>
                                  <strong className="text-sm font-extrabold text-[#183b56] group-hover:text-[#0b6cb8]">
                                    {res.title}
                                  </strong>
                                </span>
                                <span className="font-extrabold text-[#0b6cb8]" aria-hidden="true">
                                  ↗
                                </span>
                              </a>
                            ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </section>
            );
          })}
        </main>
      </SceneSection>

      <SceneTransition variant="underground-to-village" />
      <PreschoolFooter />
    </div>
  );
}

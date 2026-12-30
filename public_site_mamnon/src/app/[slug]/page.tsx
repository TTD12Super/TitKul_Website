import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { ProductDetailPage } from "@/components/ProductDetailPage";
import { PublicArticleDetailPage } from "@/components/PublicArticleDetailPage";
import { getArticle, getMamnonCaseStudy, getProductDetail } from "@/lib/publicApi";
import { cleanProductText, isHDSchoolProduct, productKeyFor, productPresets } from "@/lib/productCatalog";
import { articleCollectionLabels } from "@/components/ArticleListPage";
import { getPublicLanguage } from "@/lib/language";

type RouteParams = Promise<{ slug: string }>;
const articleTypes = ["tin-tuc", "du-an", "dich-vu", "tinh-nang", "huong-dan", "video"];

async function findArticle(slug: string, lang: "vi" | "en") {
  try {
    return { ...(await getMamnonCaseStudy(slug, lang)), type: "case-study-mamnon" };
  } catch {
    /* Fall through to standard mamnon article collections */
  }
  for (const type of articleTypes) {
    try {
      return { ...(await getArticle(slug, type, lang)), type };
    } catch {
      /* Try next supported collection */
    }
  }
  return null;
}

export async function generateMetadata({ params }: { params: RouteParams }): Promise<Metadata> {
  const language = await getPublicLanguage();
  const { slug } = await params;
  if (isHDSchoolProduct(slug)) notFound();
  try {
    const { item } = await getProductDetail(slug, language);
    if (isHDSchoolProduct(item.title)) return { title: "Không tìm thấy trang" };
    const keyName = productKeyFor(`${item.title} ${item.slug_vi}`);
    const preset = productPresets.find((c) => c.key === keyName);
    return {
      title: preset?.detailTitle ?? item.title,
      description: cleanProductText(item.summary) || undefined,
      alternates: { canonical: `/${slug}` },
    };
  } catch {
    const result = await findArticle(slug, language);
    if (result) {
      return {
        title: result.item.title,
        description: cleanProductText(result.item.summary) || undefined,
        alternates: { canonical: `/${slug}` },
      };
    }
    return { title: "Không tìm thấy trang" };
  }
}

export default async function SlugRoute({ params }: { params: RouteParams }) {
  const language = await getPublicLanguage();
  const { slug } = await params;
  if (isHDSchoolProduct(slug)) notFound();
  const detail = await getProductDetail(slug, language).catch(() => null);
  if (detail) {
    const { item } = detail;
    const identity = `${item.title} ${item.slug_vi}`;
    if (isHDSchoolProduct(identity)) notFound();
    const keyName = productKeyFor(identity) ?? `backend-${item.id}`;
    return <ProductDetailPage product={item} keyName={keyName} detail={detail} />;
  }

  const result = await findArticle(slug, language);
  if (!result) notFound();
  const collection = articleCollectionLabels[result.type];
  return (
    <PublicArticleDetailPage
      article={result.item}
      type={result.type}
      gallery={result.gallery}
      videos={result.videos}
      stats={result.stats}
      quote={result.quote}
      related={result.related}
      returnHref={collection?.back ?? "/tin-tuc"}
      returnTitle={collection?.title ?? "Quay lại bảng tin"}
      badge={collection?.badge ?? "Bảng tin TITKUL Mầm non"}
    />
  );
}

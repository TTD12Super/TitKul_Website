import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { ProductDetailPage } from "@/components/ProductDetailPage";
import { PublicArticleDetailPage } from "@/components/PublicArticleDetailPage";
import { getArticle, getProductDetail } from "@/lib/publicApi";
import { cleanProductText, productKeyFor, productPresets } from "@/lib/productCatalog";
import { articleCollectionLabels } from "@/components/ArticleListPage";
import { getPublicLanguage } from "@/lib/language";

type RouteParams = Promise<{ slug: string }>;
const articleTypes = ["case-study", "tin-tuc", "du-an", "dich-vu", "tinh-nang", "huong-dan", "video"];

async function findArticle(slug: string, lang: "vi" | "en") {
  for (const type of articleTypes) {
    try { return { ...(await getArticle(slug, type, lang)), type }; }
    catch { /* Try the next supported public article family. */ }
  }
  return null;
}

export async function generateMetadata({ params }: { params: RouteParams }): Promise<Metadata> {
  const language = await getPublicLanguage();
  const { slug } = await params;
  try {
    const { item } = await getProductDetail(slug, language);
    const keyName = productKeyFor(`${item.title} ${item.slug_vi}`);
    const preset = productPresets.find((candidate) => candidate.key === keyName);
    return {
      title: preset?.detailTitle ?? item.title,
      description: cleanProductText(item.summary) || undefined,
      alternates: { canonical: `/${slug}` },
    };
  } catch {
    const result = await findArticle(slug, language);
    if (result) return { title: result.item.title, description: cleanProductText(result.item.summary) || undefined, alternates: { canonical: `/${slug}` } };
    return { title: "Không tìm thấy trang" };
  }
}

export default async function ProductSlugRoute({ params }: { params: RouteParams }) {
  const language = await getPublicLanguage();
  const { slug } = await params;
  try {
    const detail = await getProductDetail(slug, language);
    const { item } = detail;
    const keyName = productKeyFor(`${item.title} ${item.slug_vi}`) ?? `backend-${item.id}`;
    return <ProductDetailPage product={item} keyName={keyName} detail={detail} />;
  } catch {
    const result = await findArticle(slug, language);
    if (!result) notFound();
    const collection = articleCollectionLabels[result.type];
    return <PublicArticleDetailPage article={result.item} type={result.type} gallery={result.gallery} videos={result.videos} stats={result.stats} quote={result.quote} related={result.related} returnHref={collection?.back ?? (result.type === "case-study" ? "/case-study" : "/tin-tuc")} returnTitle={collection?.title ?? (result.type === "case-study" ? "Tất cả câu chuyện" : "Quay lại")} badge={collection?.badge ?? (result.type === "case-study" ? "Câu chuyện TITKUL" : "Video TITKUL")} />;
  }
}

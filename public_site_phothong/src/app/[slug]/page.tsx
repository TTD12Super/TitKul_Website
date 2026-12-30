import { notFound } from "next/navigation";
import type { Metadata } from "next";
import { PublicArticleDetailPage } from "@/components/PublicArticleDetailPage";
import { getArticle, getPhothongCaseStudy } from "@/lib/publicApi";
import { articleCollectionLabels } from "@/components/ArticleListPage";
import { getPublicLanguage } from "@/lib/language";

type RouteParams = Promise<{ slug: string }>;

async function findArticle(slug: string, lang: "vi" | "en") {
  try {
    return { ...(await getPhothongCaseStudy(slug, lang)), type: "case-study-phothong" };
  } catch {
    /* Try news collection next */
  }
  try {
    return { ...(await getArticle(slug, "tin-tuc", lang)), type: "tin-tuc" };
  } catch {
    return null;
  }
}

export async function generateMetadata({ params }: { params: RouteParams }): Promise<Metadata> {
  const language = await getPublicLanguage();
  const { slug } = await params;
  const result = await findArticle(slug, language);
  if (!result) return { title: "Không tìm thấy" };
  return { title: result.item.title, description: result.item.summary, alternates: { canonical: `/${slug}` } };
}

export default async function ArticleSlugRoute({ params }: { params: RouteParams }) {
  const language = await getPublicLanguage();
  const { slug } = await params;
  const result = await findArticle(slug, language);
  if (!result) notFound();
  const collection = articleCollectionLabels[result.type];
  return <PublicArticleDetailPage article={result.item} type={result.type} gallery={result.gallery} videos={result.videos} stats={result.stats} quote={result.quote} related={result.related} returnHref={collection?.back ?? "/tin-tuc"} returnTitle={collection?.title ?? "Quay lại"} badge={collection?.badge ?? "Tin tức"} />;
}

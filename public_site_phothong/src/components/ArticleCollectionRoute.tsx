import { ArticleListPage } from "./ArticleListPage";
import { getArticles, getPhothongCaseStudies } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export type ArticleSearchParams = Promise<{ p?: string | string[] }>;

export async function ArticleCollectionRoute({ type, searchParams }: { type: string; searchParams: ArticleSearchParams }) {
  const language = await getPublicLanguage();
  const params = await searchParams;
  const pageValue = Array.isArray(params.p) ? params.p[0] : params.p;
  const requestedPage = Number.parseInt(pageValue ?? "1", 10);
  const page = Number.isFinite(requestedPage) && requestedPage > 0 ? requestedPage : 1;
  let data: { items: Awaited<ReturnType<typeof getArticles>>["items"]; total: number } = { items: [], total: 0 };
  try {
    data =
      type === "case-study" || type === "case-study-phothong"
        ? await getPhothongCaseStudies(page, 6, language)
        : await getArticles(type, page, 6, language);
  } catch {
    data = { items: [], total: 0 };
  }
  return <ArticleListPage type={type} items={data.items} page={page} total={data.total} />;
}

import type { Metadata } from "next";
import { SearchResultsPage } from "@/components/SearchResultsPage";
import { searchPublicSite } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

type SearchParams = Promise<{ keyword?: string | string[]; q?: string | string[]; p?: string | string[] }>;
export async function generateMetadata({ searchParams }: { searchParams: SearchParams }): Promise<Metadata> {
  const params = await searchParams;
  const value = Array.isArray(params.keyword) ? params.keyword[0] : Array.isArray(params.q) ? params.q[0] : params.keyword ?? params.q;
  return { title: value ? `Tìm kiếm: ${value}` : "Tìm kiếm", robots: { index: false, follow: true } };
}
export default async function SearchRoute({ searchParams }: { searchParams: SearchParams }) {
  const language = await getPublicLanguage();
  const params = await searchParams;
  const keyword = Array.isArray(params.keyword) ? params.keyword[0] : params.keyword;
  const q = Array.isArray(params.q) ? params.q[0] : params.q;
  const query = (keyword ?? q ?? "").trim().slice(0, 120);
  const pageValue = Array.isArray(params.p) ? params.p[0] : params.p;
  const parsedPage = Number.parseInt(pageValue ?? "1", 10);
  const page = Number.isFinite(parsedPage) && parsedPage > 0 ? parsedPage : 1;
  if (!query) return <SearchResultsPage query="" items={[]} total={0} page={page} />;
  try {
    const data = await searchPublicSite(query, page, language);
    return <SearchResultsPage query={query} items={data.items} total={data.total} page={page} />;
  } catch {
    return <SearchResultsPage query={query} items={[]} total={0} page={page} />;
  }
}

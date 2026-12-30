import type { Metadata } from "next";
import { SearchResultsPage } from "@/components/SearchResultsPage";
import { searchPublicSite } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "Tìm kiếm giải pháp",
  alternates: { canonical: "/tim-kiem" },
};

type SearchParams = Promise<{ keyword?: string | string[]; q?: string | string[]; p?: string | string[] }>;

export default async function SearchRoute({ searchParams }: { searchParams: SearchParams }) {
  const language = await getPublicLanguage();
  const params = await searchParams;
  const rawKeyword = params.keyword ?? params.q ?? "";
  const query = (Array.isArray(rawKeyword) ? rawKeyword[0] : rawKeyword).trim();
  const rawPage = Array.isArray(params.p) ? params.p[0] : params.p;
  const parsedPage = Number.parseInt(rawPage ?? "1", 10);
  const page = Number.isFinite(parsedPage) && parsedPage > 0 ? parsedPage : 1;

  if (!query) {
    return <SearchResultsPage query="" items={[]} total={0} page={1} />;
  }

  try {
    const res = await searchPublicSite(query, page, language);
    return <SearchResultsPage query={query} items={res.items} total={res.total} page={res.page} />;
  } catch {
    return <SearchResultsPage query={query} items={[]} total={0} page={page} />;
  }
}

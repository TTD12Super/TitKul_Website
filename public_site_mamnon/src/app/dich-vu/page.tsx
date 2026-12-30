import type { Metadata } from "next";
import { ArticleCollectionRoute, type ArticleSearchParams } from "@/components/ArticleCollectionRoute";

export const metadata: Metadata = { title: "Dịch vụ đồng hành", alternates: { canonical: "/dich-vu" } };
export default function ServicesRoute({ searchParams }: { searchParams: ArticleSearchParams }) {
  return <ArticleCollectionRoute type="dich-vu" searchParams={searchParams} />;
}

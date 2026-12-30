import type { Metadata } from "next";
import { ArticleCollectionRoute, type ArticleSearchParams } from "@/components/ArticleCollectionRoute";

export const metadata: Metadata = { title: "Tính năng nổi bật", alternates: { canonical: "/tinh-nang-noi-bat" } };
export default function FeaturesRoute({ searchParams }: { searchParams: ArticleSearchParams }) {
  return <ArticleCollectionRoute type="tinh-nang" searchParams={searchParams} />;
}

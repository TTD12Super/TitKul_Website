import type { Metadata } from "next";
import { ArticleCollectionRoute, type ArticleSearchParams } from "@/components/ArticleCollectionRoute";

export const metadata: Metadata = { title: "Tin tức", alternates: { canonical: "/tin-tuc" } };
export default function NewsRoute({ searchParams }: { searchParams: ArticleSearchParams }) { return <ArticleCollectionRoute type="tin-tuc" searchParams={searchParams} />; }

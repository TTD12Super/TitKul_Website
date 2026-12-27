import type { Metadata } from "next";
import { ArticleCollectionRoute, type ArticleSearchParams } from "@/components/ArticleCollectionRoute";

export const metadata: Metadata = { title: "Hướng dẫn sử dụng", alternates: { canonical: "/huong-dan-su-dung" } };
export default function GuidesRoute({ searchParams }: { searchParams: ArticleSearchParams }) { return <ArticleCollectionRoute type="huong-dan" searchParams={searchParams} />; }

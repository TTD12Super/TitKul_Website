import type { Metadata } from "next";
import { ArticleCollectionRoute, type ArticleSearchParams } from "@/components/ArticleCollectionRoute";

export const metadata: Metadata = { title: "Case Study", alternates: { canonical: "/case-study" } };
export default function CaseStudyRoute({ searchParams }: { searchParams: ArticleSearchParams }) { return <ArticleCollectionRoute type="case-study" searchParams={searchParams} />; }

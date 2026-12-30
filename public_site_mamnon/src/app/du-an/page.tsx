import type { Metadata } from "next";
import { ArticleCollectionRoute, type ArticleSearchParams } from "@/components/ArticleCollectionRoute";

export const metadata: Metadata = { title: "Dự án mầm non", alternates: { canonical: "/du-an" } };
export default function ProjectsRoute({ searchParams }: { searchParams: ArticleSearchParams }) {
  return <ArticleCollectionRoute type="du-an" searchParams={searchParams} />;
}

import type { Metadata } from "next";
import { CaseStudyPage } from "@/components/CaseStudyPage";
import { getArticles, type PublicArticle } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "Case Study",
  description: "Những hoạt động trực tiếp, chương trình tập huấn và câu chuyện đồng hành của TITKUL cùng các trường học.",
  alternates: { canonical: "/case-study" },
};

export default async function CaseStudyRoute() {
  const language = await getPublicLanguage();
  let cases: PublicArticle[] = [];
  try {
    cases = (await getArticles("case-study", 1, 6, language)).items;
  } catch {
    cases = [];
  }
  return <CaseStudyPage cases={cases} />;
}

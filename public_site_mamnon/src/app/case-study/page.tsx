import type { Metadata } from "next";
import { CaseStudyPage } from "@/components/CaseStudyPage";
import { getMamnonCaseStudies, type PublicArticle } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "Case Study Mầm non — Câu chuyện đồng hành cùng trường mầm non",
  description:
    "Câu chuyện triển khai và đồng hành chuyển đổi số dành riêng cho khối trường mầm non trên hệ thống TITKUL.",
  alternates: { canonical: "/case-study" },
};

export default async function CaseStudyRoute() {
  const language = await getPublicLanguage();
  let cases: PublicArticle[] = [];
  try {
    cases = (await getMamnonCaseStudies(1, 24, language)).items;
  } catch {
    cases = [];
  }
  return <CaseStudyPage cases={cases} />;
}

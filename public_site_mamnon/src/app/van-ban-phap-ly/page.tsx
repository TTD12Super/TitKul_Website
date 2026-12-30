import type { Metadata } from "next";
import { StaticInfoPage } from "@/components/StaticInfoPage";
import { getStaticPage } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "Văn bản pháp lý",
  alternates: { canonical: "/van-ban-phap-ly" },
};

export default async function LegalRoute() {
  const language = await getPublicLanguage();
  try {
    return <StaticInfoPage item={(await getStaticPage("van-ban-phap-ly", language)).item} />;
  } catch {
    return <StaticInfoPage item={{ type: "van-ban-phap-ly", title: "Văn bản pháp lý" }} />;
  }
}

import type { Metadata } from "next";
import { GuideLibraryPage, apiGuideResources } from "@/components/GuideLibraryPage";
import { getSiteGuides, type SiteGuide } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "Thư viện Hướng dẫn sử dụng",
  description: "Tài liệu và video hướng dẫn sử dụng Website Quản Lý Trường Mầm Non & TITKUL Zalo MiniApp.",
  alternates: { canonical: "/huong-dan-su-dung" },
};

export default async function GuideLibraryRoute() {
  const language = await getPublicLanguage();
  const [resources, siteGuides] = await Promise.all([
    apiGuideResources(language),
    getSiteGuides(language).catch((): SiteGuide[] => []),
  ]);
  return <GuideLibraryPage apiResources={resources} siteGuides={siteGuides} />;
}

import type { Metadata } from "next";
import { GuideLibraryPage, apiGuideResources } from "@/components/GuideLibraryPage";
import { getSiteGuides, type SiteGuide } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = { title: "Hướng dẫn sử dụng", alternates: { canonical: "/huong-dan-su-dung" } };
export default async function GuidesRoute() {
  const language = await getPublicLanguage();
  const [apiResources, siteGuides] = await Promise.all([
    apiGuideResources(language),
    getSiteGuides(language).catch((): SiteGuide[] => []),
  ]);
  return <GuideLibraryPage apiResources={apiResources} siteGuides={siteGuides} />;
}

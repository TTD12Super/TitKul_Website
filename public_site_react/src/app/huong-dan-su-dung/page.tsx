import type { Metadata } from "next";
import { GuideLibraryPage, apiGuideResources } from "@/components/GuideLibraryPage";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = { title: "Hướng dẫn sử dụng", alternates: { canonical: "/huong-dan-su-dung" } };
export default async function GuidesRoute() {
  const language = await getPublicLanguage();
  const apiResources = await apiGuideResources(language);
  return <GuideLibraryPage apiResources={apiResources} />;
}

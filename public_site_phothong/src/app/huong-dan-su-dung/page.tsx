import type { Metadata } from "next";
import { PhothongGuidePage } from "@/components/PhothongGuidePage";
import { getSiteGuides, type SiteGuide } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = { title: "Hướng dẫn sử dụng", alternates: { canonical: "/huong-dan-su-dung" } };

export default async function GuideRoute() {
  const language = await getPublicLanguage();
  const guides = await getSiteGuides(language).catch((): SiteGuide[] => []);
  return <PhothongGuidePage guides={guides} />;
}

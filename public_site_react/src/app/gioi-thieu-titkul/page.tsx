import type { Metadata } from "next";
import { StaticInfoPage } from "@/components/StaticInfoPage";
import { getStaticPage } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = { title: "Giới thiệu TITKUL", alternates: { canonical: "/gioi-thieu-titkul" } };
export default async function AboutRoute() {
  const language = await getPublicLanguage();
  try { return <StaticInfoPage item={(await getStaticPage("gioi-thieu", language)).item} />; }
  catch { return <StaticInfoPage item={{ type: "gioi-thieu" }} />; }
}

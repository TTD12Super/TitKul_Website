import type { Metadata } from "next";
import { RebuildHomePage } from "@/components/RebuildHomePage";
import { getHome, getStaticPage } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "TITKUL | Công nghệ giáo dục",
  description: "Hệ sinh thái giải pháp số TITKUL kết nối nhà trường, giáo viên, học sinh và phụ huynh.",
  alternates: { canonical: "/trang-chu" },
};

export default async function CurrentHome() {
  const language = await getPublicLanguage();
  const [data, about] = await Promise.all([
    getHome("current", language).catch(() => null),
    getStaticPage("gioi-thieu", language).then((response) => response.item).catch(() => null),
  ]);
  return <RebuildHomePage data={data} about={about} />;
}

import type { Metadata } from "next";
import { RebuildHomePage } from "@/components/RebuildHomePage";
import { getHome } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "TITKUL | Công nghệ giáo dục",
  description: "Hệ sinh thái giải pháp số TITKUL kết nối nhà trường, giáo viên, học sinh và phụ huynh.",
  alternates: { canonical: "/trang-chu" },
};

export default async function CurrentHome() {
  const language = await getPublicLanguage();
  let data = null;
  try {
    data = await getHome("current", language);
  } catch {
    data = null;
  }
  return <RebuildHomePage data={data} />;
}

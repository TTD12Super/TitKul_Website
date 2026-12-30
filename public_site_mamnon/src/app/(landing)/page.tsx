import type { Metadata } from "next";
import {
  getArticles,
  getMamnonCaseStudies,
  getStaticPage,
  getVideos,
  type PublicArticle,
  type PublicVideo,
} from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";
import { loadVerifiedPreschoolGuides } from "@/preschool/guideResources";
import { PreschoolHomePage } from "@/components/preschool/sections/PreschoolHomePage";

export const metadata: Metadata = {
  title: "TITKUL Mầm non — Công nghệ đồng hành cùng trường mầm non",
  description:
    "Cùng TITKUL kết nối nhà trường, giáo viên và phụ huynh mầm non qua Website Quản Lý Trường Học, Sổ bé ngoan điện tử, Thực đơn BMI và Zalo MiniApp.",
  alternates: { canonical: "/" },
};

export default async function Home() {
  const language = await getPublicLanguage();
  const loadArticles = (type: string) =>
    getArticles(type, 1, 3, language)
      .then((r) => r.items)
      .catch((): PublicArticle[] => []);

  const [news, cases, videos, guides, about] = await Promise.all([
    loadArticles("tin-tuc"),
    getMamnonCaseStudies(1, 3, language)
      .then((r) => r.items)
      .catch((): PublicArticle[] => []),
    getVideos(1, 6, language)
      .then((r) => r.items)
      .catch((): PublicVideo[] => []),
    loadVerifiedPreschoolGuides(language).catch(() => []),
    getStaticPage("gioi-thieu", language)
      .then((r) => r.item)
      .catch(() => null),
  ]);

  return (
    <PreschoolHomePage
      news={news}
      cases={cases}
      videos={videos}
      guides={guides}
      about={about}
    />
  );
}

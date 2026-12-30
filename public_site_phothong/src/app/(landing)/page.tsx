import { SiteHomePage } from "@/components/SiteHomePage";
import { getArticles, getPhothongCaseStudies, type PublicArticle } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export default async function Home() {
  const language = await getPublicLanguage();
  const [news, cases] = await Promise.all([
    getArticles("tin-tuc", 1, 3, language).then((r) => r.items).catch((): PublicArticle[] => []),
    getPhothongCaseStudies(1, 3, language).then((r) => r.items).catch((): PublicArticle[] => []),
  ]);
  return <SiteHomePage news={news} cases={cases} />;
}

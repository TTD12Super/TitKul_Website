import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { SafeImage } from "./SafeImage";
import type { PublicArticle } from "@/lib/publicApi";
import { SITE_NAME, SITE_TAGLINE } from "@/lib/site";

function imagePath(path?: string): string {
  if (!path) return "/assets/images/titkul/practical/digital-transformation-event.png";
  if (/^(https?:)?\/\//i.test(path) || path.startsWith("/")) return path;
  return `/upload/news/${path.split("/").map(encodeURIComponent).join("/")}`;
}

function ArticleGrid({ title, href, items }: { title: string; href: string; items: PublicArticle[] }) {
  return <section className="space-y-6">
    <header className="flex items-end justify-between gap-4">
      <h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy">{title}</h2>
      <a href={href} className="text-sm font-bold text-tk-blue hover:text-tk-red">Xem tất cả →</a>
    </header>
    {items.length ? <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6">
      {items.map((item) => <a key={item.id} href={`/${item.slug_vi}`} className="group rounded-3xl overflow-hidden border border-tk-line bg-white shadow-sm hover:shadow-xl transition flex flex-col">
        <div className="h-48 overflow-hidden"><SafeImage src={imagePath(item.photo)} alt={item.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" loading="lazy" /></div>
        <div className="p-5"><h3 className="text-base font-extrabold text-tk-navy group-hover:text-tk-blue leading-snug">{item.title}</h3></div>
      </a>)}
    </div> : <div className="rounded-2xl border border-dashed border-tk-line bg-tk-mist p-10 text-center text-sm font-semibold text-tk-muted">Chưa có bài viết</div>}
  </section>;
}

/** Home skeleton: hero placeholder + latest news + case studies pulled from Sota. */
export function SiteHomePage({ news, cases }: { news: PublicArticle[]; cases: PublicArticle[] }) {
  return <>
    <RebuildHeader />
    <main className="bg-white">
      <section className="border-b border-tk-line py-20 lg:py-28">
        <div className="max-w-7xl mx-auto px-6 text-center space-y-5">
          <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-tk-navy">{SITE_NAME}</h1>
          <p className="text-tk-muted max-w-2xl mx-auto text-lg">{SITE_TAGLINE}</p>
        </div>
      </section>
      <div className="max-w-7xl mx-auto px-6 py-16 space-y-16">
        <ArticleGrid title="Tin tức mới" href="/tin-tuc" items={news} />
        <ArticleGrid title="Case Study" href="/case-study" items={cases} />
      </div>
    </main>
    <SiteFooter />
  </>;
}

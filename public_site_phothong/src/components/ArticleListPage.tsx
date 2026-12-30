import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { SafeImage } from "./SafeImage";
import type { PublicArticle } from "@/lib/publicApi";
import { cleanProductText } from "@/lib/productCatalog";

export const articleCollectionLabels: Record<string, { title: string; badge: string; back: string }> = {
  "tin-tuc": { title: "Tin tức", badge: "Tin tức", back: "/tin-tuc" },
  "case-study": { title: "Case Study", badge: "Câu chuyện triển khai", back: "/case-study" },
  "case-study-phothong": { title: "Case Study", badge: "Case Study Phổ thông", back: "/case-study" },
  "du-an": { title: "Dự án", badge: "TITKUL", back: "/du-an" },
  "dich-vu": { title: "Dịch vụ", badge: "Dịch vụ TITKUL", back: "/dich-vu" },
  "tinh-nang": { title: "Tính năng nổi bật", badge: "TITKUL", back: "/tinh-nang-noi-bat" },
  "huong-dan": { title: "Hướng dẫn sử dụng", badge: "Thư viện hướng dẫn", back: "/huong-dan-su-dung" },
};

function formatDate(value?: number | string): string {
  if (!value) return "";
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("vi-VN", { day: "2-digit", month: "2-digit", year: "numeric" }).format(date);
}

function imagePath(path?: string): string {
  if (!path) return "/assets/images/titkul/practical/digital-transformation-event.png";
  if (/^(https?:)?\/\//i.test(path) || path.startsWith("/")) return path;
  return `/upload/news/${path.split("/").map(encodeURIComponent).join("/")}`;
}

export function ArticleListPage({ type, items, page = 1, total = 0 }: { type: string; items: PublicArticle[]; page?: number; total?: number }) {
  const labels = articleCollectionLabels[type] ?? articleCollectionLabels["tin-tuc"];
  const first = items[0];
  const sides = items.slice(1, 3);
  const rest = items.slice(3);
  const totalPages = Math.ceil(total / 6);

  return <>
    <RebuildHeader />
    <main data-view="news" className="bg-white overflow-x-clip">
      <section className="relative overflow-hidden bg-white tk-dot-light border-b border-tk-line py-16 lg:py-20"><div className="absolute -right-20 -top-20 w-72 h-72 rounded-full border border-dashed border-tk-blue/20 tk-spin-slow pointer-events-none" /><div className="relative z-10 max-w-7xl mx-auto px-6 text-center space-y-4"><span className="inline-flex items-center gap-2 px-3.5 py-1 rounded-full bg-tk-blue-soft text-tk-blue text-[11px] font-bold uppercase tracking-[0.16em]"><span className="w-1.5 h-1.5 rounded-full bg-tk-red" />{labels.badge}</span><h1 className="tk-hero-title text-4xl sm:text-5xl font-extrabold tracking-tight text-tk-navy">{labels.title}</h1></div></section>
      <div className="max-w-7xl mx-auto px-6 py-16 space-y-14">
        {first ? <>
          <section className="grid lg:grid-cols-12 gap-6 data-content" aria-label="Bài viết nổi bật">
            <a href={`/${first.slug_vi}`} className="lg:col-span-7 group relative rounded-3xl overflow-hidden border border-tk-line bg-white shadow-[0_12px_36px_rgba(7,27,67,0.07)] hover:shadow-[0_22px_50px_rgba(7,27,67,0.12)] transition-all flex flex-col min-w-0"><div className="relative h-[300px] sm:h-[360px] overflow-hidden"><SafeImage src={imagePath(first.photo)} alt={first.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" fetchPriority="high" /><span className="absolute top-4 left-4 px-3.5 py-1 rounded-full bg-tk-red text-white text-[11px] font-bold uppercase tracking-wider shadow">Nổi bật</span></div><div className="p-7 space-y-3 flex-1 flex flex-col justify-between bg-white"><div className="space-y-2.5"><h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy leading-snug group-hover:text-tk-blue transition">{first.title}</h2>{first.summary && <p className="text-sm text-tk-muted leading-relaxed">{cleanProductText(first.summary)}</p>}</div><div className="flex items-center justify-between pt-3 text-xs font-semibold text-tk-muted border-t border-slate-100"><time>{formatDate(first.created_at)}</time><span className="text-tk-blue font-bold group-hover:translate-x-1 transition-transform">Xem chi tiết →</span></div></div></a>
            <div className="lg:col-span-5 flex flex-col gap-6">{sides.map((item) => <a key={item.id} href={`/${item.slug_vi}`} className="group flex-1 rounded-3xl overflow-hidden border border-tk-line bg-white shadow-sm hover:shadow-xl transition flex flex-col min-w-0"><div className="h-44 overflow-hidden"><SafeImage src={imagePath(item.photo)} alt={item.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" loading="lazy" /></div><div className="p-5 flex-1 flex flex-col justify-between"><div><h2 className="text-base font-extrabold text-tk-navy group-hover:text-tk-blue transition leading-snug">{item.title}</h2>{item.summary && <p className="text-xs text-tk-muted mt-1.5 leading-relaxed">{cleanProductText(item.summary)}</p>}</div><time className="text-[11px] font-semibold text-tk-muted mt-3">{formatDate(item.created_at)}</time></div></a>)}</div>
          </section>
          {rest.length > 0 && <><div className="flex items-center gap-4"><span className="h-[1px] flex-1 bg-tk-line" /><span className="text-[11px] font-bold uppercase tracking-[0.18em] text-tk-muted">Bài viết khác</span><span className="h-[1px] flex-1 bg-tk-line" /></div><section className="grid sm:grid-cols-2 lg:grid-cols-3 gap-7 data-content" aria-label="Các bài viết khác">{rest.map((item) => <article key={item.id} className="group rounded-2xl overflow-hidden border border-tk-line bg-white hover:border-tk-blue/40 hover:shadow-lg transition flex flex-col min-w-0"><a href={`/${item.slug_vi}`} className="h-48 overflow-hidden"><SafeImage src={imagePath(item.photo)} alt={item.title} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" loading="lazy" /></a><div className="p-6 flex-1 flex flex-col"><time className="text-[11px] font-semibold text-tk-muted">{formatDate(item.created_at)}</time><h2 className="text-lg font-extrabold text-tk-navy mt-1.5 mb-2 group-hover:text-tk-blue transition leading-snug"><a href={`/${item.slug_vi}`}>{item.title}</a></h2>{item.summary && <p className="text-sm text-tk-muted flex-1 line-clamp-2">{cleanProductText(item.summary)}</p>}<a href={`/${item.slug_vi}`} className="mt-4 text-sm font-bold text-tk-blue hover:text-tk-red transition">Xem chi tiết →</a></div></article>)}</section></>}
          {totalPages > 1 && <nav aria-label="Phân trang" className="flex justify-center gap-2 pt-4 data-content">{Array.from({ length: totalPages }, (_, index) => index + 1).map((pageNumber) => pageNumber === page ? <span key={pageNumber} className="w-10 h-10 rounded-xl bg-tk-blue text-white text-sm font-bold grid place-items-center shadow-sm" aria-current="page">{pageNumber}</span> : <a key={pageNumber} href={`${labels.back}?p=${pageNumber}`} className="w-10 h-10 rounded-xl border border-tk-line bg-white text-tk-navy text-sm font-semibold grid place-items-center hover:border-tk-blue hover:text-tk-blue transition">{pageNumber}</a>)}</nav>}
        </> : <div className="rounded-2xl border border-dashed border-tk-line bg-tk-mist p-12 text-center"><h2 className="text-xl font-bold text-tk-navy">Chưa có bài viết</h2></div>}
      </div>
    </main>
    <SiteFooter />
  </>;
}

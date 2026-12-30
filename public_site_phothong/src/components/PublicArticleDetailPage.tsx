"use client";

import { useEffect, useRef, useState } from "react";
import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { PUBLIC_NEWS_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicArticle, PublicArticleGalleryItem } from "@/lib/publicApi";
import { cleanProductText } from "../lib/productCatalog";

type ArticleQuote = { title?: string; link_video?: string } | null;
type ArticleStat = { title?: string; link_video?: string };

function mediaPath(path?: string): string | null {
  if (!path) return null;
  if (/^https?:\/\//i.test(path) || path.startsWith("/")) return path;
  return `/upload/news/${path.split("/").map(encodeURIComponent).join("/")}`;
}

function safeUrl(value: string, image = false): string | null {
  const url = value.trim();
  if (!url || url.startsWith("//")) return null;
  if (/^https?:\/\//i.test(url)) return url;
  if (!image && /^(mailto|tel):/i.test(url)) return url;
  if (url.startsWith("/") || (!image && url.startsWith("#"))) return url;
  if (/^[a-z][a-z0-9+.-]*:/i.test(url)) return null;
  return `/${url.replace(/^\.\//, "")}`;
}

function attr(value: string): string {
  return value.replace(/&/g, "&amp;").replace(/"/g, "&quot;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
}

const richTags = new Set([
  "article", "section", "header", "footer", "aside",
  "p", "br", "hr", "h1", "h2", "h3", "h4", "h5", "h6",
  "strong", "b", "em", "i", "u", "s", "sub", "sup", "mark", "small", "code", "pre",
  "ul", "ol", "li", "blockquote", "div", "span", "a", "img", "table", "thead", "tbody",
  "tfoot", "tr", "th", "td", "figure", "figcaption",
]);
const voidTags = new Set(["br", "hr", "img"]);
const encodedTagPattern =
  /&(?:lt|#0*60|#x0*3c);\s*\/?\s*(?:p|div|article|section|header|footer|aside|h[1-6]|ul|ol|li|br|hr|strong|b|em|i|u|s|span|a|img|blockquote|figure|figcaption|table|thead|tbody|tfoot|tr|th|td|sub|sup|mark|small|pre|code)\b/i;

function decodeLegacyHtml(raw: string): string {
  if (!/<[a-zA-Z!/]/.test(raw) && encodedTagPattern.test(raw)) {
    return raw.replace(
      /&(lt|gt|quot|apos|#0*39|#x0*27|#0*34|#x0*22|#0*60|#x0*3c|#0*62|#x0*3e|amp);/gi,
      (full, entity: string) => {
        const key = entity.toLowerCase();
        if (key === "lt" || /^#0*60$/.test(key) || /^#x0*3c$/.test(key)) return "<";
        if (key === "gt" || /^#0*62$/.test(key) || /^#x0*3e$/.test(key)) return ">";
        if (key === "quot" || /^#0*34$/.test(key) || /^#x0*22$/.test(key)) return '"';
        if (key === "apos" || /^#0*39$/.test(key) || /^#x0*27$/.test(key)) return "'";
        if (key === "amp") return "&";
        return full;
      }
    );
  }
  return raw;
}

export function sanitizeRichHtml(value?: string): string {
  let input = decodeLegacyHtml(value ?? "")
    .replace(/<!--[\s\S]*?-->/g, "")
    .replace(/<(script|style|object|embed|form|iframe|svg|math)\b[^>]*>[\s\S]*?<\/\1\s*>/gi, "");
  input = input.replace(/<(script|style|object|embed|form|iframe|svg|math)\b[^>]*\/?>/gi, "");

  if (input.trim() && !/<\/?[a-zA-Z][a-zA-Z0-9-]*\b[^>]*>/.test(input)) {
    return input
      .replace(/\r\n/g, "\n")
      .replace(/\r/g, "\n")
      .trim()
      .split(/\n[ \t]*\n+/)
      .map((para) =>
        para
          .split("\n")
          .map((line) => line.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;"))
          .join("<br />")
          .trim()
      )
      .filter(Boolean)
      .map((inner) => `<p>${inner}</p>`)
      .join("\n\n");
  }

  const tagPattern = /<\/?([a-z][a-z0-9-]*)\b([^>]*)>/gi;
  let output = "";
  let cursor = 0;
  for (const match of input.matchAll(tagPattern)) {
    const index = match.index ?? 0;
    output += input.slice(cursor, index);
    cursor = index + match[0].length;
    const tagName = (match[1] ?? "").toLowerCase();
    if (!richTags.has(tagName)) continue;
    const closing = match[0].startsWith("</");
    if (closing) {
      if (!voidTags.has(tagName)) output += `</${tagName}>`;
      continue;
    }

    const rawAttributes = match[2] ?? "";
    const found = new Map<string, string>();
    let fallbackDataHref = "";
    const attributePattern = /([a-z][a-z0-9_-]*)\s*(?:=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+)))?/gi;
    for (const attributeMatch of rawAttributes.matchAll(attributePattern)) {
      const name = (attributeMatch[1] ?? "").toLowerCase();
      const value = attributeMatch[2] ?? attributeMatch[3] ?? attributeMatch[4] ?? "";
      if (["class", "title", "alt"].includes(name) && /^[\w\s.,:;!?()/\-\u00C0-\u1EF9]{0,180}$/.test(value)) found.set(name, value);
      if (["width", "height", "colspan", "rowspan"].includes(name) && /^\d{1,4}$/.test(value)) found.set(name, value);
      if (name === "align" && /^(left|center|right|justify)$/i.test(value)) found.set(name, value.toLowerCase());
      if (name === "href" && tagName === "a") {
        const safe = safeUrl(value);
        if (safe) found.set(name, safe);
      }
      if (name === "data-href" && tagName === "a") {
        fallbackDataHref = value;
      }
      if (name === "src" && tagName === "img") {
        const safe = mediaPath(value);
        if (safe && safeUrl(safe, true)) found.set(name, safe);
      }
      if (name === "target" && value === "_blank" && tagName === "a") found.set(name, value);
    }
    if (tagName === "a" && !found.has("href") && fallbackDataHref) {
      const safeFallback = safeUrl(fallbackDataHref);
      if (safeFallback) found.set("href", safeFallback);
    }
    if (tagName === "img" && !found.has("src")) continue;
    const attributes = [...found.entries()].map(([name, value]) => ` ${name}="${attr(value)}"`).join("");
    const rel = tagName === "a" && found.get("target") === "_blank" ? ' rel="noopener noreferrer"' : "";
    output += `<${tagName}${attributes}${rel}${voidTags.has(tagName) ? " />" : ">"}`;
  }
  return output + input.slice(cursor);
}

function youtubeId(url: string): string | null {
  return url.match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?.*v=|embed\/|shorts\/))([a-zA-Z0-9_-]{11})/)?.[1] ?? null;
}

export function PublicArticleDetailPage({
  article,
  type = article.type,
  gallery = [],
  videos = [],
  stats = [],
  quote,
  related = [],
  returnHref = "/case-study",
  returnTitle = "Tất cả câu chuyện",
  badge = "Câu chuyện TITKUL",
}: {
  article: PublicArticle;
  type?: string;
  gallery?: PublicArticleGalleryItem[];
  videos?: PublicArticleGalleryItem[];
  stats?: ArticleStat[];
  quote?: ArticleQuote;
  related?: PublicArticle[];
  returnHref?: string;
  returnTitle?: string;
  badge?: string;
}) {
  const [activeImage, setActiveImage] = useState<number | null>(null);
  const richBodyRef = useRef<HTMLDivElement>(null);
  const summary = cleanProductText(article.summary);
  const safeBody = sanitizeRichHtml(article.body);
  const image = mediaPath(article.photo);
  const isCaseStudy = type === "case-study" || type === "case-study-phothong";
  const photos = gallery.filter((item) => (item.val === type || (isCaseStudy && item.val === "case-study")) && item.photo).map((item) => ({ ...item, src: mediaPath(item.photo) })).filter((item): item is PublicArticleGalleryItem & { src: string } => Boolean(item.src));
  const usableVideos = videos.filter((item) => item.link_video && youtubeId(item.link_video));

  useEffect(() => {
    if (activeImage === null) return;
    document.body.classList.add("site-modal-open");
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setActiveImage(null);
      if (event.key === "ArrowRight") setActiveImage((current) => current === null ? null : (current + 1) % photos.length);
      if (event.key === "ArrowLeft") setActiveImage((current) => current === null ? null : (current - 1 + photos.length) % photos.length);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.classList.remove("site-modal-open");
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [activeImage, photos.length]);

  useEffect(() => {
    const container = richBodyRef.current;
    if (!container) return;
    const images = Array.from(container.querySelectorAll("img"));
    const onImageError = (event: Event) => {
      const image = event.currentTarget as HTMLImageElement;
      if (image.getAttribute("src") === PUBLIC_NEWS_IMAGE_FALLBACK) return;
      image.src = PUBLIC_NEWS_IMAGE_FALLBACK;
    };
    images.forEach((image) => image.addEventListener("error", onImageError));
    return () => images.forEach((image) => image.removeEventListener("error", onImageError));
  }, [safeBody]);

  return <>
    <RebuildHeader />
    <main data-view="article-detail" data-article-type={type} className="bg-white overflow-x-clip">
      <section className="bg-white tk-dot-light border-b border-tk-line py-16 lg:py-20"><div className="max-w-7xl mx-auto px-6">
        <a href={returnHref} className="text-sm font-bold text-tk-blue hover:text-tk-red transition">← {returnTitle}</a>
        <p className="text-xs font-bold uppercase tracking-[0.16em] text-tk-blue mt-8">{badge}</p>
        <h1 className="tk-hero-title text-4xl sm:text-5xl font-extrabold text-tk-navy mt-3">{article.title}</h1>
        {summary && <p className="text-lg text-tk-muted mt-5 leading-relaxed">{summary}</p>}
      </div></section>
      <section className="max-w-7xl mx-auto px-6 py-12 sm:py-16 grid lg:grid-cols-12 gap-10 items-start">
        <article className="lg:col-span-8 min-w-0 space-y-6 text-tk-muted leading-relaxed">
          {image && <SafeImage src={image} alt={article.title} className="rounded-2xl border border-tk-line shadow-md w-full max-h-[520px] object-cover" fetchPriority="high" />}
          {stats.length > 0 && isCaseStudy && <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-3" aria-label="Kết quả triển khai">{stats.slice(0, 4).map((stat, index) => <div key={`${stat.title}-${index}`} className="rounded-2xl border border-tk-line bg-tk-mist p-4"><strong className="block text-2xl font-extrabold text-tk-blue">{cleanProductText(stat.link_video)}</strong><span className="mt-1 block text-xs font-semibold text-tk-muted">{cleanProductText(stat.title)}</span></div>)}</div>}
          {article.body && <div ref={richBodyRef} className="rich-content max-w-none text-tk-muted leading-relaxed" dangerouslySetInnerHTML={{ __html: safeBody }} />}
          {isCaseStudy && quote?.title && <blockquote className="rounded-2xl bg-tk-mist border-l-4 border-tk-red p-6 text-base italic text-tk-navy">“{cleanProductText(quote.title)}”{quote.link_video && <cite className="mt-3 block text-sm not-italic text-tk-muted">{cleanProductText(quote.link_video)}</cite>}</blockquote>}

          {photos.length > 0 && <section className="pt-6"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Hình ảnh thực tế</p><h2 className="mt-2 text-2xl font-extrabold text-tk-navy">Khoảnh khắc triển khai</h2><div className="mt-5 grid sm:grid-cols-2 gap-4">{photos.map((photo, index) => <button type="button" key={`${photo.src}-${index}`} data-lightbox={photo.src} data-caption={photo.title || article.title} onClick={() => setActiveImage(index)} className="group cursor-zoom-in overflow-hidden rounded-2xl border border-tk-line bg-white text-left"><SafeImage src={photo.src} alt={photo.title || article.title} className="w-full aspect-[4/3] object-cover group-hover:scale-[1.02] transition" loading="lazy" />{photo.title && <span className="block p-3 text-sm font-semibold text-tk-navy">{photo.title}</span>}</button>)}</div></section>}

          {usableVideos.length > 0 && <section className="pt-6"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Video</p><h2 className="mt-2 text-2xl font-extrabold text-tk-navy">Xem nội dung liên quan</h2><div className="mt-5 grid sm:grid-cols-2 gap-4">{usableVideos.map((video, index) => { const id = youtubeId(video.link_video ?? ""); if (!id) return null; const url = safeUrl(video.link_video ?? ""); return <a key={`${id}-${index}`} href={url ?? undefined} target="_blank" rel="noopener noreferrer" className="group overflow-hidden rounded-2xl border border-tk-line"><SafeImage className="aspect-video w-full object-cover group-hover:scale-[1.02] transition" src={`https://img.youtube.com/vi/${id}/hqdefault.jpg`} alt={video.title || "Video TITKUL"} loading="lazy" /><strong className="block p-4 text-sm text-tk-navy">{video.title}</strong></a>; })}</div></section>}
        </article>
        <aside className="lg:col-span-4"><div className="sticky top-28 p-6 rounded-2xl bg-tk-mist border border-tk-line space-y-4"><span className="w-8 h-1 bg-tk-red block" /><h2 className="text-xl font-extrabold text-tk-navy">Cần trao đổi thêm?</h2><p className="text-sm text-tk-muted">Liên hệ trực tiếp đội ngũ TITKUL để trao đổi nhu cầu của đơn vị bạn.</p><a href="/lien-he" className="block text-center py-3 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm transition">Liên hệ TITKUL ↗</a>{related.length > 0 && <div className="border-t border-tk-line pt-4"><p className="text-[10px] font-bold uppercase tracking-widest text-tk-red">Bài viết liên quan</p>{related.slice(0, 3).map((item) => <a key={item.id} href={`/${item.slug_vi}`} className="mt-3 block text-sm font-bold text-tk-navy hover:text-tk-blue">{item.title}</a>)}</div>}</div></aside>
      </section>
    </main>
    {activeImage !== null && photos[activeImage] && <div role="dialog" aria-modal="true" aria-label={photos[activeImage].title || article.title} onClick={(event) => { if (event.target === event.currentTarget) setActiveImage(null); }} className="fixed inset-0 z-[220] flex items-center justify-center bg-tk-navy/90 backdrop-blur-md p-4"><button type="button" aria-label="Ảnh trước" onClick={() => setActiveImage((activeImage - 1 + photos.length) % photos.length)} className="absolute left-3 sm:left-8 top-1/2 -translate-y-1/2 w-11 h-11 rounded-full bg-white/10 hover:bg-white/20 text-white text-2xl">‹</button><figure className="max-w-6xl w-full"><SafeImage src={photos[activeImage].src} alt={photos[activeImage].title || article.title} className="max-h-[78vh] w-full object-contain rounded-xl" /><figcaption className="mt-4 text-center text-sm font-bold text-white">{photos[activeImage].title || article.title}</figcaption></figure><button type="button" aria-label="Ảnh tiếp theo" onClick={() => setActiveImage((activeImage + 1) % photos.length)} className="absolute right-3 sm:right-8 top-1/2 -translate-y-1/2 w-11 h-11 rounded-full bg-white/10 hover:bg-white/20 text-white text-2xl">›</button><button type="button" aria-label="Đóng ảnh" onClick={() => setActiveImage(null)} className="absolute top-4 right-4 w-10 h-10 rounded-full bg-white text-tk-navy text-2xl shadow-lg">×</button></div>}
    <SiteFooter />
  </>;
}

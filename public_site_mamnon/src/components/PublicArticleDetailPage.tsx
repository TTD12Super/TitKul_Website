"use client";

import React, { useEffect, useRef, useState } from "react";
import { PUBLIC_NEWS_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicArticle, PublicArticleGalleryItem } from "@/lib/publicApi";
import { cleanProductText } from "../lib/productCatalog";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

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

function formatViDate(value?: number | string): string {
  if (!value) return "";
  const d = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(d.getTime())) return "";
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(d);
}

/**
 * Section 12.3 — Storybook / Children's Newspaper Article Reader:
 * Warm cream reading sheet with high contrast, cartoon breadcrumb, mascots framing the margins,
 * full rich HTML content support (`sanitizeRichHtml`), gallery lightbox & related articles!
 */
export function PublicArticleDetailPage({
  article,
  type = article.type,
  gallery = [],
  videos = [],
  stats = [],
  quote,
  related = [],
  returnHref = "/tin-tuc",
  returnTitle = "Quay lại bảng tin",
  badge = "Bảng tin TITKUL Mầm non",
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
  const isCaseStudy = type === "case-study" || type === "case-study-mamnon";
  const photos = gallery
    .filter((item) => (item.val === type || (isCaseStudy && item.val === "case-study")) && item.photo)
    .map((item) => ({ ...item, src: mediaPath(item.photo) }))
    .filter((item): item is PublicArticleGalleryItem & { src: string } => Boolean(item.src));
  const usableVideos = videos.filter((item) => item.link_video && youtubeId(item.link_video));
  const publishedDate = formatViDate(article.created_at);

  useEffect(() => {
    if (activeImage === null) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setActiveImage(null);
      if (event.key === "ArrowRight") setActiveImage((cur) => (cur === null ? null : (cur + 1) % photos.length));
      if (event.key === "ArrowLeft")
        setActiveImage((cur) => (cur === null ? null : (cur - 1 + photos.length) % photos.length));
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [activeImage, photos.length]);

  useEffect(() => {
    const container = richBodyRef.current;
    if (!container) return;
    const images = Array.from(container.querySelectorAll("img"));
    const onImageError = (event: Event) => {
      const img = event.currentTarget as HTMLImageElement;
      if (img.getAttribute("src") === PUBLIC_NEWS_IMAGE_FALLBACK) return;
      img.src = PUBLIC_NEWS_IMAGE_FALLBACK;
    };
    images.forEach((img) => img.addEventListener("error", onImageError));
    return () => images.forEach((img) => img.removeEventListener("error", onImageError));
  }, [safeBody]);

  return (
    <div className="pk-world min-h-screen">
      <SceneSection
        bgKey={type === "case-study" || type === "case-study-mamnon" ? "bg05_ground_stories" : "bg02_sky_about"}
        className="pb-14"
      >
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-6">
          <div className="mb-5">
            <PlayfulButton href={returnHref} variant="cloud" size="sm" icon="crayon-back">
              {returnTitle}
            </PlayfulButton>
          </div>

          <div className="pk-cloud-card p-6 sm:p-9 space-y-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="rounded-full bg-[#ffe89e] px-3.5 py-1 text-xs font-extrabold text-[#7d491b]">
                📖 {badge}
              </span>
              {publishedDate && (
                <time className="rounded-full bg-[#eef9ff] px-3 py-1 text-xs font-extrabold text-[#0b6cb8]">
                  🗓️ {publishedDate}
                </time>
              )}
            </div>
            <h1 className="pk-display text-3xl sm:text-4xl lg:text-5xl font-extrabold leading-tight text-[#183b56]">
              {article.title}
            </h1>
            {summary && (
              <p className="pk-body-lead font-semibold text-[#2e5370]">{summary}</p>
            )}
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="clouds-to-meadow" />

      {/* Warm Cream Reading Sheet */}
      <SceneSection bgKey="bg03_ground_products" className="py-12 sm:py-16">
        <main
          data-view="article-detail"
          data-article-type={type}
          className="mx-auto max-w-7xl px-4 pb-14 sm:px-6 sm:pb-16 grid gap-8 lg:grid-cols-12 items-start"
        >
          <article className="lg:col-span-8 pk-storybook-card p-6 sm:p-10 space-y-6 min-w-0">
            {image && (
              <SafeImage
                src={image}
                alt={article.title}
                fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                className="w-full max-h-[480px] rounded-3xl border-4 border-white object-cover shadow-md"
                fetchPriority="high"
              />
            )}

            {stats.length > 0 && (type === "case-study" || type === "case-study-mamnon") && (
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4" aria-label="Kết quả triển khai">
                {stats.slice(0, 4).map((stat, idx) => (
                  <div
                    key={`${stat.title}-${idx}`}
                    className="rounded-2xl border-2 border-[#ebd09c] bg-[#fff8e5] p-4"
                  >
                    <strong className="pk-display block text-2xl font-extrabold text-[#0b6cb8]">
                      {cleanProductText(stat.link_video)}
                    </strong>
                    <span className="mt-1 block text-xs font-bold text-[#2e5370]">
                      {cleanProductText(stat.title)}
                    </span>
                  </div>
                ))}
              </div>
            )}

            {article.body && (
              <div
                ref={richBodyRef}
                className="pk-article-prose rich-content max-w-none"
                dangerouslySetInnerHTML={{ __html: safeBody }}
              />
            )}

            {(type === "case-study" || type === "case-study-mamnon") && quote?.title && (
              <blockquote className="rounded-2xl border-l-4 border-[#ff9b35] bg-[#fff5dd] p-5 text-base font-bold italic text-[#5e371e]">
                “{cleanProductText(quote.title)}”
                {quote.link_video && (
                  <cite className="mt-2 block text-sm not-italic text-[#4a6b84]">
                    — {cleanProductText(quote.link_video)}
                  </cite>
                )}
              </blockquote>
            )}

            {photos.length > 0 && (
              <section className="space-y-4 pt-4 border-t-2 border-dashed border-[#e5cca0]">
                <h2 className="pk-display text-2xl font-extrabold text-[#183b56]">
                  📸 Hình ảnh thực tế
                </h2>
                <div className="grid gap-4 sm:grid-cols-2">
                  {photos.map((photo, idx) => (
                    <button
                      key={`${photo.src}-${idx}`}
                      type="button"
                      onClick={() => setActiveImage(idx)}
                      className="pk-sticker-card cursor-zoom-in overflow-hidden p-2.5 text-left"
                    >
                      <SafeImage
                        src={photo.src}
                        fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                        alt={photo.title || article.title}
                        className="aspect-[4/3] w-full rounded-xl object-cover"
                        loading="lazy"
                      />
                      {photo.title && (
                        <span className="mt-2 block px-2 text-xs sm:text-sm font-extrabold text-[#183b56]">
                          {photo.title}
                        </span>
                      )}
                    </button>
                  ))}
                </div>
              </section>
            )}

            {usableVideos.length > 0 && (
              <section className="space-y-4 pt-4 border-t-2 border-dashed border-[#e5cca0]">
                <h2 className="pk-display text-2xl font-extrabold text-[#183b56]">
                  🎬 Video liên quan
                </h2>
                <div className="grid gap-4 sm:grid-cols-2">
                  {usableVideos.map((v, idx) => {
                    const id = youtubeId(v.link_video ?? "");
                    if (!id) return null;
                    const url = safeUrl(v.link_video ?? "");
                    return (
                      <a
                        key={`${id}-${idx}`}
                        href={url ?? undefined}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="pk-sticker-card overflow-hidden p-2.5"
                      >
                        <SafeImage
                          src={`https://img.youtube.com/vi/${id}/hqdefault.jpg`}
                          alt={v.title || "Video TITKUL"}
                          className="aspect-video w-full rounded-xl object-cover"
                          loading="lazy"
                        />
                        <strong className="mt-2 block px-2 text-sm font-extrabold text-[#183b56]">
                          {v.title}
                        </strong>
                      </a>
                    );
                  })}
                </div>
              </section>
            )}
          </article>

          {/* Sidebar with Squirrel/Elephant Mascot & Related Stories */}
          <aside className="lg:col-span-4 space-y-6">
            <div className="pk-wood-frame lg:sticky lg:top-24">
              <div className="pk-wood-frame__paper p-6 space-y-4">
                <div className="flex items-center gap-3">
                  <AnimatedMascot id="squirrel" size={72} />
                  <div>
                    <span className="text-xs font-extrabold uppercase text-[#b85200]">
                      Đồng hành mầm non
                    </span>
                    <h2 className="pk-display text-xl font-extrabold text-[#183b56]">
                      Cần tư vấn cho trường?
                    </h2>
                  </div>
                </div>
                <p className="text-sm font-semibold text-[#2e5370]">
                  Đội ngũ TITKUL sẵn sàng trình diễn demo trực tiếp Website &amp; Zalo MiniApp theo quy trình riêng của nhà trường.
                </p>
                <PlayfulButton href="/lien-he" variant="candy-mango" icon="phone" className="w-full">
                  Liên hệ tư vấn ngay
                </PlayfulButton>

                {related.length > 0 && (
                  <div className="border-t-2 border-dashed border-[#e5cca0] pt-4 space-y-2.5">
                    <p className="text-xs font-extrabold uppercase tracking-wider text-[#7d491b]">
                      📚 Bài viết cùng chuyên mục
                    </p>
                    {related.slice(0, 4).map((item) => (
                      <a
                        key={item.id}
                        href={`/${item.slug_vi}`}
                        className="block rounded-xl bg-white border border-[#ecd5aa] p-3 text-sm font-extrabold text-[#183b56] hover:border-[#209cee] hover:text-[#0b6cb8]"
                      >
                        {item.title}
                      </a>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </aside>
        </main>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />
      <PreschoolFooter />

      {activeImage !== null && photos[activeImage] && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={photos[activeImage].title || article.title}
          onClick={(e) => {
            if (e.target === e.currentTarget) setActiveImage(null);
          }}
          className="fixed inset-0 z-[220] flex items-center justify-center bg-[#183b56]/88 backdrop-blur-sm p-4"
        >
          <div className="relative w-full max-w-5xl rounded-[32px] border-4 border-white bg-[#fffdf6] p-4 shadow-2xl">
            <button
              type="button"
              aria-label="Đóng ảnh"
              onClick={() => setActiveImage(null)}
              className="absolute -right-3 -top-3 z-10 inline-flex h-12 w-12 items-center justify-center rounded-full border-[3px] border-white bg-[#ff6868] text-lg font-extrabold text-white shadow-[0_4px_0_#a62222] cursor-pointer"
            >
              ✕
            </button>
            <SafeImage
              src={photos[activeImage].src}
              alt={photos[activeImage].title || article.title}
              className="max-h-[76vh] w-full rounded-2xl bg-[#fff8e5] object-contain"
            />
            <p className="pt-3 text-center pk-display text-base font-extrabold text-[#183b56]">
              {photos[activeImage].title || article.title}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

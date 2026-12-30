"use client";

import React, { useEffect, useState } from "react";
import {
  PUBLIC_PRODUCT_IMAGE_FALLBACK,
  PUBLIC_PRODUCT_MEDIA_FALLBACK,
  PUBLIC_VIDEO_IMAGE_FALLBACK,
  SafeImage,
} from "./SafeImage";
import type { PublicProduct, PublicProductDetail } from "@/lib/publicApi";
import {
  cleanProductText,
  productPresets,
  productKeyFor,
  websiteProductCopy,
  miniappProductCopy,
  defaultProductFaqs,
  defaultProductWorkflow,
  productDetailCopy,
  type ProductPreset,
  type ProductTextPair,
} from "@/lib/productCatalog";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";
import {
  StorybookLaptopMockup,
  StorybookPhoneMockup,
} from "@/components/preschool/product/DeviceMockups";

type DetailFeature = { id?: number; title?: string; description?: string; photo?: string };

function youtubeEmbedUrl(url: string): string | null {
  const match = url.match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?.*v=|embed\/|shorts\/))([a-zA-Z0-9_-]{11})/);
  return match ? `https://www.youtube-nocookie.com/embed/${match[1]}?autoplay=1&rel=0` : null;
}

function youtubePosterUrl(url: string): string | null {
  const match = url.match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?.*v=|embed\/|shorts\/))([a-zA-Z0-9_-]{11})/);
  return match ? `https://img.youtube.com/vi/${match[1]}/hqdefault.jpg` : null;
}

function isVideoFile(url: string): boolean {
  return /\.(mp4|webm|ogg)(?:[?#]|$)/i.test(url);
}

function isGuideVideo(title?: string): boolean {
  const value = cleanProductText(title)
    .toLocaleLowerCase("vi-VN")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/đ/g, "d");
  return value.includes("hdsd") || value.includes("huong dan");
}

function drivePreviewUrl(url: string): string | null {
  const match = url.match(/drive\.google\.com\/file\/d\/([a-zA-Z0-9_-]+)/);
  return match ? `https://drive.google.com/file/d/${match[1]}/preview` : null;
}

function publicImagePath(path: string | undefined, bucket: "photo" | "product" | "news" = "product"): string {
  if (!path) return "/assets/images/titkul/titkul-company-logo.png";
  if (/^(https?:)?\/\//i.test(path) || path.startsWith("data:") || path.startsWith("/")) return path;
  return `/upload/${bucket}/${path.split("/").map(encodeURIComponent).join("/")}`;
}

/**
 * Section 12.2 — Dedicated Storybook Product Detail Pages:
 * - Website Mầm non -> "Ngôi trường thông minh" (`bear` + `owl`)
 * - Mini App Mầm non -> "Chiếc điện thoại kỳ diệu trên Zalo" (`rabbit` + `elephant`)
 * - H2School / HDSchool -> "Bạn đồng hành di động" (`giraffe`)
 */
export function ProductDetailPage({
  product,
  keyName,
  detail,
  staticSpec = false,
}: {
  product: PublicProduct;
  keyName: string;
  detail?: PublicProductDetail;
  staticSpec?: boolean;
}) {
  const matchedPreset: ProductPreset | undefined = productPresets.find((item) => item.key === keyName);
  const fallbackKey = productKeyFor(`${product.title} ${product.slug_vi}`);
  const preset: ProductPreset | undefined = matchedPreset ?? productPresets.find((item) => item.key === fallbackKey);
  const copy = productDetailCopy[(preset?.key ?? keyName) as ProductPreset["key"]];

  const title = preset?.detailTitle ?? product.title;
  const bodyText = cleanProductText(product.body);
  const intro =
    keyName === "website"
      ? websiteProductCopy.description
      : keyName === "miniapp" && (staticSpec || !bodyText)
      ? miniappProductCopy.description
      : cleanProductText(product.summary) || preset?.description || "";
  const body =
    keyName === "website"
      ? websiteProductCopy.body
      : keyName === "miniapp"
      ? miniappProductCopy.body
      : [bodyText || intro].filter(Boolean);

  const galleryImages = (detail?.gallery ?? []).map((item) => publicImagePath(item.photo)).filter(Boolean);
  const images = preset?.images.length
    ? [...preset.images]
    : galleryImages.length
    ? galleryImages
    : product.photo
    ? [publicImagePath(product.photo)]
    : [];

  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null);
  const [videoIndex, setVideoIndex] = useState<number | null>(null);
  const [openFaqs, setOpenFaqs] = useState<number[]>([0]);

  const metaTags = preset?.metaTags ?? ["Giải pháp TITKUL Mầm non"];
  const audience = preset?.audience ?? productPresets[0].audience;
  const db = detail?.detail_content;
  const capabilities: DetailFeature[] = db?.capabilities?.length
    ? db.capabilities
    : (copy?.capabilities ?? []).map(([t, d]) => ({ title: t, description: d }));
  const highlights: DetailFeature[] = db?.highlights?.length
    ? db.highlights
    : (copy?.highlights ?? []).map((t) => ({ title: t }));
  const benefits: DetailFeature[] = db?.benefits?.length
    ? db.benefits
    : (copy?.benefits ?? []).map(([t, d]) => ({ title: t, description: d }));
  const workflow: ProductTextPair[] = copy?.workflow ?? defaultProductWorkflow;
  const faqs: ProductTextPair[] = copy?.faqs ?? defaultProductFaqs;
  const resources = copy?.resources ?? [];

  const h2SchoolWebsiteVideo = "https://www.youtube.com/watch?v=_69claMiRrg";
  const h2SchoolMiniAppVideo = "https://www.youtube.com/watch?v=UmklFjqvgoc";
  const productVideos = detail?.videos ?? [];
  const miniAppEmbed = youtubeEmbedUrl(h2SchoolMiniAppVideo);
  const videoEntries =
    keyName === "miniapp" &&
    !productVideos.some((video) => youtubeEmbedUrl(video.link_video ?? "") === miniAppEmbed)
      ? [
          ...productVideos,
          { title: "MiniApp Quản Lý Mầm Non H2School", link_video: h2SchoolMiniAppVideo },
        ]
      : productVideos;

  const videos = videoEntries.flatMap((video) => {
    const url = video.link_video ?? "";
    const youtubeEmbed = youtubeEmbedUrl(url);
    if ((!youtubeEmbed && !drivePreviewUrl(url)) || isGuideVideo(video.title)) return [];
    if (
      keyName === "h2school" &&
      (youtubeEmbed === miniAppEmbed || youtubeEmbed === youtubeEmbedUrl(h2SchoolWebsiteVideo))
    ) {
      return [];
    }

    return [{
      title: cleanProductText(video.title) || title,
      url,
      poster: youtubePosterUrl(url) ?? images[0] ?? "/assets/images/titkul/titkul-company-logo.png",
    }];
  });

  const heroMascot = keyName === "miniapp" ? "rabbit" : keyName === "h2school" ? "giraffe" : "bear";
  const themeStoryLabel =
    keyName === "website"
      ? "🏫 Ngôi trường thông minh · Trung tâm điều hành mầm non"
      : keyName === "miniapp"
      ? "📱 Chiếc điện thoại kỳ diệu · Mở ngay trên Zalo"
      : "🌟 Ứng dụng đồng hành cùng bé tới trường";

  useEffect(() => {
    if (lightboxIndex === null && videoIndex === null) return;
    const onEsc = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setLightboxIndex(null);
        setVideoIndex(null);
      }
    };
    window.addEventListener("keydown", onEsc);
    return () => window.removeEventListener("keydown", onEsc);
  }, [lightboxIndex, videoIndex]);

  return (
    <div className="pk-world min-h-screen">
      {/* 1. Product Hero Scene */}
      <SceneSection
        bgKey={keyName === "miniapp" ? "bg03_ground_products" : "bg01_sky_hero"}
        className="pb-16"
      >
        <PreschoolHeader />
        <main data-view="product-detail" className="mx-auto max-w-7xl px-4 sm:px-6 pt-6">
          {/* Storybook Breadcrumb + Product Switcher Pills */}
          <div className="mb-6 flex flex-wrap items-center justify-between gap-3">
            <PlayfulButton href="/san-pham" variant="cloud" size="sm" icon="crayon-back">
              Khu vườn sản phẩm
            </PlayfulButton>

            <nav aria-label="Chuyển nhanh sản phẩm" className="flex flex-wrap gap-2">
              {productPresets.map((item) => {
                const href = `/san-pham?detail=${item.key}`;
                const active = item.key === keyName;
                return active ? (
                  <span
                    key={item.key}
                    aria-current="page"
                    className="rounded-full border-2 border-white bg-[#ffd83d] px-4 py-1.5 text-xs font-extrabold text-[#183b56] shadow-[0_3px_0_#b87900]"
                  >
                    ★ {item.shortName}
                  </span>
                ) : (
                  <a
                    key={item.key}
                    href={href}
                    className="rounded-full border-2 border-white bg-white/95 px-4 py-1.5 text-xs font-extrabold text-[#2e5370] hover:bg-[#eef9ff]"
                  >
                    {item.shortName}
                  </a>
                );
              })}
            </nav>
          </div>

          <div className="grid gap-10 lg:grid-cols-12 items-center">
            <div className="lg:col-span-6">
              <div className="pk-cloud-card p-6 sm:p-8 space-y-4">
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-block rounded-full bg-[#ffe89e] px-3.5 py-1 text-xs font-extrabold text-[#7d491b]">
                    {themeStoryLabel}
                  </span>
                  <AnimatedMascot id={heroMascot} size={72} />
                </div>

                <h1 className="pk-sticker-title pk-h1-hero text-[#183b56]">
                  {title}
                </h1>

                {intro && (
                  <p className="pk-body-lead font-semibold text-[#2e5370]">{intro}</p>
                )}

                <div className="flex flex-wrap gap-2" id="detailMetaTags">
                  {metaTags.map((tag) => (
                    <span
                      key={tag}
                      className="rounded-full border-2 border-[#bce3fb] bg-[#eef9ff] px-3 py-1 text-xs font-extrabold text-[#0b6cb8]"
                    >
                      {tag}
                    </span>
                  ))}
                </div>

                <div className="flex flex-wrap items-center gap-3 pt-2">
                  <PlayfulButton href="/lien-he" variant="candy-mango" size="lg" icon="phone">
                    Đăng ký tư vấn &amp; demo
                  </PlayfulButton>
                  <PlayfulButton href="#pd-gallery" variant="wood" size="md" icon="wood-explore">
                    Xem ảnh giao diện ↓
                  </PlayfulButton>
                </div>
              </div>
            </div>

            <div className="lg:col-span-6 flex justify-center" id="detailHeroMedia">
              {keyName === "website" ? (
                <StorybookLaptopMockup
                  src={images[0] ?? PUBLIC_PRODUCT_MEDIA_FALLBACK}
                  alt={title}
                  caption={title}
                />
              ) : (
                <div className="flex items-center justify-center gap-4">
                  <StorybookPhoneMockup
                    src={images[0] ?? PUBLIC_PRODUCT_MEDIA_FALLBACK}
                    alt={title}
                    badge={preset?.badge ?? "Mobile"}
                    className="-rotate-3"
                  />
                  {images[1] && (
                    <StorybookPhoneMockup
                      src={images[1]}
                      alt={`${title} màn hình 2`}
                      badge="Thực tế"
                      className="hidden sm:inline-block rotate-3"
                    />
                  )}
                </div>
              )}
            </div>
          </div>
        </main>
      </SceneSection>

      <SceneTransition variant="clouds-to-meadow" />

      {/* 2. Product Overview, Audience & Capabilities in Meadow & Playground */}
      <SceneSection bgKey="bg02_sky_about" className="py-16 sm:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-12" id="pd-overview">
          <div className="grid gap-8 lg:grid-cols-12 items-start">
            <div className="lg:col-span-7 pk-wood-frame">
              <div className="pk-wood-frame__paper p-6 sm:p-8 space-y-4">
                <span className="inline-block rounded-full bg-[#e3f7ff] px-3 py-1 text-xs font-extrabold text-[#0b6cb8]">
                  ✨ Giới thiệu giải pháp
                </span>
                <h2 className="pk-display pk-h2-sec font-extrabold text-[#183b56]">
                  {preset?.overview ?? title}
                </h2>
                {body.map((p, idx) => (
                  <p key={idx} className="text-sm sm:text-base font-semibold leading-relaxed text-[#2e5370]">
                    {p}
                  </p>
                ))}
              </div>
            </div>

            <aside className="lg:col-span-5 pk-sticker-card p-6 sm:p-7 space-y-4">
              <div className="flex items-center justify-between">
                <span className="rounded-full bg-[#dcf8c6] px-3.5 py-1 text-xs font-extrabold text-[#1e7a3b]">
                  👨‍👩‍👧 Phù hợp dành cho
                </span>
                <AnimatedMascot id="giraffe" size={62} />
              </div>
              <div className="space-y-3" id="detailAudience">
                {audience.map(([name, desc], idx) => (
                  <article
                    key={name}
                    className="flex items-start gap-3 rounded-2xl border-2 border-[#e6dec9] bg-white p-4"
                  >
                    <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[#ffd83d] text-xs font-extrabold text-[#5e371e]">
                      {String(idx + 1).padStart(2, "0")}
                    </span>
                    <div>
                      <h3 className="pk-display text-base font-extrabold text-[#183b56]">{name}</h3>
                      <p className="mt-0.5 text-xs sm:text-sm font-semibold text-[#2e5370]">{desc}</p>
                    </div>
                  </article>
                ))}
              </div>
            </aside>
          </div>

          {/* Capabilities & Highlights */}
          {(capabilities.length > 0 || highlights.length > 0) && (
            <div className="space-y-8" id="pd-capabilities">
              {capabilities.length > 0 && (
                <div>
                  <h2 className="pk-sticker-title pk-h2-sec text-center mb-7">
                    Các phân hệ <span className="text-[#1267cc]">chức năng chính</span>
                  </h2>
                  <div id="detailCapabilities" className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
                    {capabilities.map((cap, idx) => (
                      <article key={cap.id ?? cap.title ?? idx} className="pk-sticker-card p-5 space-y-2.5">
                        <div className="flex items-center justify-between">
                          <span className="grid h-10 w-10 place-items-center rounded-2xl bg-[#ffe89e] text-base font-extrabold text-[#7d491b]">
                            {cap.photo ? (
                              <SafeImage
                                src={publicImagePath(cap.photo, "photo")}
                                fallbackSrc={PUBLIC_PRODUCT_IMAGE_FALLBACK}
                                alt=""
                                className="h-7 w-7 object-contain"
                              />
                            ) : (
                              `0${idx + 1}`
                            )}
                          </span>
                          <span aria-hidden="true">⭐</span>
                        </div>
                        <h3 className="pk-display text-lg font-extrabold text-[#183b56]">
                          {cleanProductText(cap.title)}
                        </h3>
                        {cap.description && (
                          <p className="text-xs sm:text-sm font-semibold leading-relaxed text-[#2e5370]">
                            {cleanProductText(cap.description)}
                          </p>
                        )}
                      </article>
                    ))}
                  </div>
                </div>
              )}

              {highlights.length > 0 && (
                <div className="pk-cloud-card p-6 sm:p-8" id="pd-highlights">
                  <h3 className="pk-display text-2xl font-extrabold text-[#183b56] mb-4">
                    🌈 Điểm nổi bật trên {title}
                  </h3>
                  <div id="detailHighlights" className="grid gap-3 md:grid-cols-2">
                    {highlights.map((hl, idx) => (
                      <div
                        key={hl.id ?? hl.title ?? idx}
                        className="flex items-start gap-3 rounded-2xl border-2 border-[#d7eefb] bg-[#f6fcff] p-3.5"
                      >
                        <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-[#40b96c] text-xs font-extrabold text-white">
                          ✓
                        </span>
                        <span className="text-sm font-bold text-[#183b56]">
                          {cleanProductText(hl.title)}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </SceneSection>

      <SceneTransition variant="meadow-hills" />

      {/* 3. Real Screenshot Gallery & Benefits on Playground */}
      <SceneSection bgKey="bg04_ground_benefits" className="py-16 sm:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-14">
          {/* Screenshot Gallery */}
          <section id="pd-gallery" className="space-y-6">
            <div className="text-center space-y-2">
              <span className="inline-block rounded-full border-2 border-white bg-[#fff8e5] px-4 py-1 text-xs font-extrabold text-[#b85200]">
                🖼️ Thư viện giao diện thực tế · Bấm vào ảnh để phóng to
              </span>
              <h2 className="pk-sticker-title pk-h2-sec">
                Trải nghiệm <span className="text-[#1e8744]">trực quan, rõ ràng</span>
              </h2>
            </div>

            <div id="detailGallery" className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
              {images.map((src, idx) => {
                const caption = `${title} · Màn hình ${String(idx + 1).padStart(2, "0")}`;
                return (
                  <button
                    key={src}
                    type="button"
                    onClick={() => setLightboxIndex(idx)}
                    aria-label={`Phóng to ${caption}`}
                    className="pk-sticker-card group cursor-zoom-in overflow-hidden p-3 text-left"
                  >
                    <span className="flex h-[270px] items-center justify-center overflow-hidden rounded-2xl bg-[#fff8e5] p-2">
                      <SafeImage
                        src={src}
                        fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK}
                        alt={caption}
                        className="h-full max-w-full rounded-xl object-contain transition-transform duration-300 group-hover:scale-105"
                        loading="lazy"
                      />
                    </span>
                    <span className="mt-2.5 flex items-center justify-between px-2 text-xs sm:text-sm font-extrabold text-[#183b56]">
                      <span>{caption}</span>
                      <span className="text-[#0b6cb8]">🔍 Phóng to</span>
                    </span>
                  </button>
                );
              })}
            </div>
          </section>

          {/* Benefits & 4-Step Workflow */}
          {benefits.length > 0 && (
            <section id="pd-benefits" className="pk-wood-frame">
              <div className="pk-wood-frame__paper p-6 sm:p-8 space-y-6">
                <h2 className="pk-display text-2xl sm:text-3xl font-extrabold text-[#183b56]">
                  🌟 Giá trị thiết thực mang lại cho Nhà trường &amp; Phụ huynh
                </h2>
                <div id="detailBenefits" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
                  {benefits.map((b, idx) => (
                    <article
                      key={b.id ?? b.title ?? idx}
                      className="rounded-2xl border-2 border-[#ebd09c] bg-white p-4 space-y-1.5"
                    >
                      <span className="inline-block rounded-full bg-[#ffe89e] px-2.5 py-0.5 text-xs font-extrabold text-[#7d491b]">
                        Lợi ích 0{idx + 1}
                      </span>
                      <h3 className="pk-display text-base font-extrabold text-[#183b56]">
                        {cleanProductText(b.title)}
                      </h3>
                      {b.description && (
                        <p className="text-xs sm:text-sm font-semibold text-[#2e5370]">
                          {cleanProductText(b.description)}
                        </p>
                      )}
                    </article>
                  ))}
                </div>
              </div>
            </section>
          )}

          {/* 4-Step Deployment Workflow */}
          <section className="space-y-6">
            <h2 className="pk-sticker-title pk-h2-sec text-center">
              Quy trình <span className="text-[#e06d06]">4 bước đồng hành</span> tại trường
            </h2>
            <div id="detailWorkflow" className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {workflow.map(([stepTitle, desc], idx) => (
                <article key={stepTitle} className="pk-cloud-card p-5 space-y-2">
                  <span className="inline-grid h-9 w-9 place-items-center rounded-2xl bg-[#209cee] text-sm font-extrabold text-white">
                    0{idx + 1}
                  </span>
                  <h3 className="pk-display text-lg font-extrabold text-[#183b56]">{stepTitle}</h3>
                  <p className="text-xs sm:text-sm font-semibold text-[#2e5370]">{desc}</p>
                </article>
              ))}
            </div>
          </section>
        </div>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />

      {/* 4. Owl's Related Guides, Product Videos, FAQ & Related Products in Underground Wonderland */}
      <SceneSection bgKey="bg06_underground_discovery" className="py-16 sm:py-20">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-12">
          {/* Guides & Product Videos */}
          {(resources.length > 0 || videos.length > 0) && (
            <section id="pd-guides" className="pk-crystal-card p-6 sm:p-8 space-y-6">
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <AnimatedMascot id="owl" size={78} />
                  <div>
                    <span className="text-xs font-extrabold uppercase text-[#734bb0]">
                      🦉 Tài liệu hướng dẫn sử dụng liên quan
                    </span>
                    <h2 className="pk-display text-2xl font-extrabold text-[#183b56]">
                      Hướng dẫn sử dụng {title}
                    </h2>
                  </div>
                </div>
                <PlayfulButton
                  href={`/huong-dan-su-dung#guide-${keyName}`}
                  variant="candy-ocean"
                  size="sm"
                  icon="book"
                >
                  Thư viện HDSD đầy đủ
                </PlayfulButton>
              </div>

              {resources.length > 0 && (
                <div className="grid gap-3 md:grid-cols-3">
                  {resources.map((res) => (
                    <a
                      key={res.url}
                      href={res.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex flex-col justify-between rounded-2xl border-2 border-[#ebd2a4] bg-white p-4 hover:border-[#209cee] transition"
                    >
                      <div>
                        <span className="inline-block rounded-full bg-[#fff1c2] px-2.5 py-0.5 text-[11px] font-extrabold text-[#7d491b]">
                          {res.typeLabel}
                        </span>
                        <strong className="mt-2 block text-sm font-extrabold text-[#183b56]">
                          {res.title}
                        </strong>
                      </div>
                      <span className="mt-3 text-xs font-extrabold text-[#0b6cb8]">
                        Mở tài liệu ↗
                      </span>
                    </a>
                  ))}
                </div>
              )}

              {videos.length > 0 && (
                <div id="detailVideos" className="grid gap-4 sm:grid-cols-2 pt-2">
                  {videos.map((v, idx) => (
                    <button
                      key={`${v.url}-${idx}`}
                      type="button"
                      onClick={() => setVideoIndex(idx)}
                      className="group flex items-center gap-3 rounded-2xl border-2 border-[#f0cf95] bg-[#fff8e5] p-3 text-left cursor-pointer hover:bg-white"
                    >
                      <div className="relative h-16 w-28 shrink-0 overflow-hidden rounded-xl bg-slate-200">
                        <SafeImage
                          src={v.poster}
                          fallbackSrc={PUBLIC_VIDEO_IMAGE_FALLBACK}
                          alt={v.title}
                          className="h-full w-full object-cover"
                          loading="lazy"
                        />
                        <span className="absolute inset-0 grid place-items-center bg-black/25 text-white font-bold">
                          ▶
                        </span>
                      </div>
                      <strong className="text-sm font-extrabold text-[#183b56] group-hover:text-[#0b6cb8]">
                        {v.title}
                      </strong>
                    </button>
                  ))}
                </div>
              )}
            </section>
          )}

          {/* FAQ Accordion */}
          {faqs.length > 0 && (
            <section id="pd-faq" className="pk-crystal-card p-6 sm:p-8 space-y-5">
              <h2 className="pk-display text-2xl sm:text-3xl font-extrabold text-[#183b56] text-center">
                ❓ Câu hỏi thường gặp từ Ban Giám Hiệu &amp; Phụ huynh
              </h2>
              <div id="detailFaqs" className="space-y-3 max-w-4xl mx-auto">
                {faqs.map(([q, a], idx) => {
                  const isOpen = openFaqs.includes(idx);
                  return (
                    <div
                      key={q}
                      className="overflow-hidden rounded-2xl border-2 border-[#e7cda0] bg-white"
                    >
                      <button
                        type="button"
                        aria-expanded={isOpen}
                        onClick={() =>
                          setOpenFaqs((cur) =>
                            cur.includes(idx) ? cur.filter((x) => x !== idx) : [...cur, idx]
                          )
                        }
                        className="flex w-full items-center justify-between gap-4 px-5 py-4 text-left cursor-pointer hover:bg-[#fff8e5]"
                      >
                        <span className="pk-display text-base font-extrabold text-[#183b56]">
                          {q}
                        </span>
                        <span className="grid h-8 w-8 shrink-0 place-items-center rounded-full bg-[#ffd83d] font-extrabold text-[#5e371e]">
                          {isOpen ? "−" : "+"}
                        </span>
                      </button>
                      {isOpen && (
                        <div className="border-t border-dashed border-[#ebd5ad] px-5 py-4 text-sm font-semibold leading-relaxed text-[#2e5370]">
                          {a}
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </section>
          )}

          {/* Related Products */}
          <section className="space-y-5">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="pk-sticker-title--on-dark pk-display text-2xl sm:text-3xl font-extrabold">
                🌈 Các giải pháp kết nối cùng hệ sinh thái TITKUL
              </h2>
              <PlayfulButton href="/san-pham" variant="cloud" size="sm" icon="wood-explore">
                Xem tất cả
              </PlayfulButton>
            </div>
            <div id="detailRelated" className="grid gap-5 md:grid-cols-3">
              {productPresets
                .filter((item) => item.key !== keyName)
                .map((item) => (
                  <a
                    key={item.key}
                    href={`/san-pham?detail=${item.key}`}
                    className="pk-sticker-card flex flex-col justify-between p-5"
                  >
                    <div>
                      <div className="mb-3 flex h-40 items-center justify-center overflow-hidden rounded-2xl bg-[#fff8e5] p-2">
                        <SafeImage
                          src={item.images[0]}
                          fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK}
                          alt={item.shortName}
                          className="h-full w-auto object-contain rounded-lg"
                          loading="lazy"
                        />
                      </div>
                      <span className="text-xs font-extrabold uppercase text-[#b85200]">
                        {item.badge}
                      </span>
                      <h3 className="pk-display mt-1 text-xl font-extrabold text-[#183b56]">
                        {item.detailTitle}
                      </h3>
                    </div>
                    <span className="mt-3 text-xs font-extrabold text-[#0b6cb8]">
                      Khám phá ngay →
                    </span>
                  </a>
                ))}
            </div>
          </section>
        </div>
      </SceneSection>

      <SceneTransition variant="underground-to-village" />
      <PreschoolFooter />

      {/* Candy Close Lightbox Modal */}
      {lightboxIndex !== null && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Ảnh giao diện phóng to"
          onClick={(e) => {
            if (e.target === e.currentTarget) setLightboxIndex(null);
          }}
          className="fixed inset-0 z-[210] flex items-center justify-center bg-[#183b56]/85 backdrop-blur-sm p-4"
        >
          <div className="relative w-full max-w-5xl rounded-[32px] border-4 border-white bg-[#fffdf6] p-4 shadow-2xl">
            <button
              type="button"
              aria-label="Đóng ảnh"
              onClick={() => setLightboxIndex(null)}
              className="absolute -right-3 -top-3 z-10 inline-flex h-12 w-12 items-center justify-center rounded-full border-[3px] border-white bg-[#ff6868] text-lg font-extrabold text-white shadow-[0_4px_0_#a62222] cursor-pointer"
            >
              ✕
            </button>
            <SafeImage
              src={images[lightboxIndex] ?? PUBLIC_PRODUCT_MEDIA_FALLBACK}
              fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK}
              alt={title}
              className="max-h-[76vh] w-full rounded-2xl bg-[#fff8e5] object-contain"
            />
            <p className="pt-3 text-center pk-display text-base font-extrabold text-[#183b56]">
              {title} · Màn hình {String(lightboxIndex + 1).padStart(2, "0")}
            </p>
          </div>
        </div>
      )}

      {/* Candy Close Video Modal */}
      {videoIndex !== null && videos[videoIndex] && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={videos[videoIndex].title}
          onClick={(e) => {
            if (e.target === e.currentTarget) setVideoIndex(null);
          }}
          className="fixed inset-0 z-[220] flex items-center justify-center bg-[#183b56]/85 backdrop-blur-sm p-4"
        >
          <div className="relative w-full max-w-5xl rounded-[32px] border-4 border-white bg-[#fffdf6] p-4 shadow-2xl">
            <button
              type="button"
              aria-label="Đóng video"
              onClick={() => setVideoIndex(null)}
              className="absolute -right-3 -top-3 z-10 inline-flex h-12 w-12 items-center justify-center rounded-full border-[3px] border-white bg-[#ff6868] text-lg font-extrabold text-white shadow-[0_4px_0_#a62222] cursor-pointer"
            >
              ✕
            </button>
            <div className="relative aspect-video overflow-hidden rounded-2xl bg-black">
              {youtubeEmbedUrl(videos[videoIndex].url) ? (
                <iframe
                  className="absolute inset-0 h-full w-full"
                  src={youtubeEmbedUrl(videos[videoIndex].url) ?? undefined}
                  title={videos[videoIndex].title}
                  allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                  allowFullScreen
                />
              ) : drivePreviewUrl(videos[videoIndex].url) ? (
                <iframe
                  className="absolute inset-0 h-full w-full"
                  src={drivePreviewUrl(videos[videoIndex].url) ?? undefined}
                  title={videos[videoIndex].title}
                  allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                  allowFullScreen
                />
              ) : isVideoFile(videos[videoIndex].url) ? (
                <video
                  className="absolute inset-0 h-full w-full object-contain"
                  src={videos[videoIndex].url}
                  controls
                  autoPlay
                  playsInline
                />
              ) : null}
            </div>
            <p className="pt-3 text-center pk-display text-base font-extrabold text-[#183b56]">
              {videos[videoIndex].title}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

"use client";

import { useEffect, useState } from "react";
import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { PUBLIC_PRODUCT_IMAGE_FALLBACK, PUBLIC_PRODUCT_MEDIA_FALLBACK, PUBLIC_VIDEO_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicProduct, PublicProductDetail } from "@/lib/publicApi";
import { cleanProductText, productPresets, productKeyFor, websiteProductCopy, miniappProductCopy, defaultProductFaqs, defaultProductWorkflow, productDetailCopy, type ProductPreset, type ProductResource, type ProductTextPair } from "@/lib/productCatalog";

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

function drivePreviewUrl(url: string): string | null {
  const match = url.match(/drive\.google\.com\/file\/d\/([a-zA-Z0-9_-]+)/);
  return match ? `https://drive.google.com/file/d/${match[1]}/preview` : null;
}

function publicImagePath(path: string | undefined, bucket: "photo" | "product" | "news" = "product"): string {
  if (!path) return "/assets/images/titkul/titkul-company-logo.png";
  if (/^(https?:)?\/\//i.test(path) || path.startsWith("data:") || path.startsWith("/")) return path;
  return `/upload/${bucket}/${path.split("/").map(encodeURIComponent).join("/")}`;
}

export function ProductDetailPage({ product, keyName, detail, staticSpec = false }: { product: PublicProduct; keyName: string; detail?: PublicProductDetail; staticSpec?: boolean }) {
  const matchedPreset: ProductPreset | undefined = productPresets.find((item) => item.key === keyName);
  const fallbackKey = productKeyFor(`${product.title} ${product.slug_vi}`);
  const preset: ProductPreset | undefined = matchedPreset ?? productPresets.find((item) => item.key === fallbackKey);
  const orderedTabs = [...productPresets.filter((item) => item.key === keyName), ...productPresets.filter((item) => item.key !== keyName)];
  const copy = staticSpec ? productDetailCopy[keyName as ProductPreset["key"]] : undefined;
  const title = preset?.detailTitle ?? product.title;
  const bodyText = cleanProductText(product.body);
  const intro = keyName === "website"
    ? websiteProductCopy.description
    : keyName === "miniapp" && (staticSpec || !bodyText)
      ? miniappProductCopy.description
      : cleanProductText(product.summary) || preset?.description || "";
  const body = keyName === "website"
    ? websiteProductCopy.body
    : keyName === "miniapp" && staticSpec
      ? miniappProductCopy.body
      : [bodyText || intro].filter(Boolean);
  const galleryImages = (detail?.gallery ?? []).map((item) => publicImagePath(item.photo)).filter(Boolean);
  const images = preset?.images.length ? [...preset.images] : galleryImages.length ? galleryImages : product.photo ? [publicImagePath(product.photo)] : [];
  const [lightboxIndex, setLightboxIndex] = useState<number | null>(null);
  const [videoIndex, setVideoIndex] = useState<number | null>(null);
  const [openFaqs, setOpenFaqs] = useState<number[]>([0]);
  const metaTags = preset?.metaTags ?? ["Sản phẩm TITKUL"];
  const audience = preset?.audience ?? productPresets[0].audience;
  const db = detail?.detail_content;
  const capabilities: DetailFeature[] = db?.capabilities?.length ? db.capabilities : (copy?.capabilities ?? []).map(([title, description]) => ({ title, description }));
  const highlights: DetailFeature[] = db?.highlights?.length ? db.highlights : (copy?.highlights ?? []).map((title) => ({ title }));
  const benefits: DetailFeature[] = db?.benefits?.length ? db.benefits : (copy?.benefits ?? []).map(([title, description]) => ({ title, description }));
  const workflow: ProductTextPair[] = copy?.workflow ?? defaultProductWorkflow;
  const hiddenGuideTitles = keyName === "website"
    ? ["HƯỚNG DẪN ĐĂNG NHẬP & PHÂN QUYỀN TÀI KHOẢN", "CÁCH ĐỌC BIỂU ĐỒ PHÂN BỐ BMI & TIẾN ĐỘ SỔ BÉ NGOAN", "QUY TRÌNH CẤU HÌNH THỰC ĐƠN & DUYỆT ĐƠN XIN NGHỈ PHÉP"]
    : keyName === "hdschool"
      ? ["ĐỐI VỚI BAN GIÁM HIỆU", "ĐỐI VỚI GIÁO VIÊN", "ĐỐI VỚI PHỤ HUYNH HỌC SINH", "ĐỐI VỚI HỌC SINH"]
      : [];
  const guides = db?.guides?.length
    ? db.guides.filter((guide) => !hiddenGuideTitles.includes(cleanProductText(guide.title).toUpperCase()))
      .map((guide) => ({ title: cleanProductText(guide.title), href: guide.slug_vi ? `/${guide.slug_vi}` : "#pd-guides" }))
    : (keyName === "website" ? [] : (copy?.guides ?? []).map((title) => ({ title, href: "#pd-guides" })));
  const resources: ProductResource[] = productDetailCopy[keyName as ProductPreset["key"]]?.resources ?? [];
  const videos = [
    ...(detail?.videos ?? []).filter((video) => typeof video.link_video === "string" && youtubeEmbedUrl(video.link_video) !== null && !(keyName === "hdschool" && cleanProductText(video.title) === "Hướng dẫn thanh toán học phí trên Ứng dụng HDSchool"))
      .map((video) => ({ title: cleanProductText(video.title) || title, url: video.link_video ?? "", poster: youtubePosterUrl(video.link_video ?? "") ?? images[0] ?? "/assets/images/titkul/titkul-company-logo.png", source: "database" as const })),
    ...resources.filter((resource) => resource.kind === "video").map((resource) => ({ title: resource.title, url: resource.url, poster: images[0] ?? "/assets/images/titkul/titkul-company-logo.png", typeLabel: resource.typeLabel, source: "resource" as const })),
  ];
  const faqs = keyName === "hdschool" ? defaultProductFaqs : [];

  useEffect(() => {
    if (lightboxIndex === null && videoIndex === null) return;
    const closeOnEscape = (event: KeyboardEvent) => {
      if (event.key === "Escape") { setLightboxIndex(null); setVideoIndex(null); }
    };
    document.body.classList.add("site-modal-open");
    window.addEventListener("keydown", closeOnEscape);
    return () => {
      window.removeEventListener("keydown", closeOnEscape);
    };
  }, [lightboxIndex, videoIndex]);

  useEffect(() => {
    if (lightboxIndex === null && videoIndex === null) document.body.classList.remove("site-modal-open");
  }, [lightboxIndex, videoIndex]);

  return (
    <>
      <RebuildHeader compact />
      <main data-view="product-detail" className="bg-white">
        <section className="relative overflow-hidden bg-white tk-grid-light border-b border-tk-line py-14 lg:py-20">
          <div className="relative z-10 max-w-7xl mx-auto px-6">
            <div className="flex flex-wrap items-center justify-between gap-4 mb-10">
              <a href="/san-pham" className="text-sm font-bold text-tk-blue hover:text-tk-red transition">← Tất cả sản phẩm</a>
              <nav className="flex flex-wrap gap-2" aria-label="Chọn sản phẩm">
                {orderedTabs.map((item) => item.key === keyName
                  ? <span key={item.key} className="px-4 py-1.5 rounded-full text-xs font-bold bg-tk-blue text-white" aria-current="page">{item.detailTitle}</span>
                  : <a key={item.key} href={item.href} className="px-4 py-1.5 rounded-full text-xs font-bold bg-tk-mist text-tk-navy border border-tk-line hover:border-tk-blue transition">{item.shortName}</a>)}
              </nav>
            </div>

            <div className="grid lg:grid-cols-12 gap-12 items-center">
              <div className="lg:col-span-6 space-y-5">
                <span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-tk-blue-soft text-tk-blue text-[11px] font-bold uppercase tracking-[0.14em]">{preset?.detailBadge ?? "Giải pháp TITKUL"}</span>
                <h1 className="tk-hero-title text-4xl sm:text-5xl lg:text-[52px] font-extrabold text-tk-navy leading-[1.08] tracking-tight">{title}</h1>
                {intro && <p className="text-tk-muted text-base sm:text-lg leading-relaxed">{intro}</p>}
                <div className="flex flex-wrap gap-2 pt-1" id="detailMetaTags">
                  {metaTags.map((tag) => <span key={tag} className="px-3 py-1 rounded-full bg-white border border-tk-line text-xs font-semibold text-tk-navy">{tag}</span>)}
                  {product.code && <span className="px-3 py-1 rounded-full bg-white border border-tk-line text-xs font-semibold text-tk-navy">{product.code}</span>}
                </div>
                <div className="flex flex-wrap items-center gap-3 pt-2">
                  <a href="/lien-he" className="px-7 py-3.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm shadow-[0_10px_26px_rgba(18,103,204,0.22)] transition">Đăng ký tư vấn &amp; demo ↗</a>
                  <a href="#pd-gallery" className="px-6 py-3.5 rounded-full bg-white border border-tk-line hover:border-tk-blue text-tk-navy font-bold text-sm transition">Xem giao diện thực tế ↓</a>
                </div>
              </div>

              <div className="lg:col-span-6 flex justify-center" id="detailHeroMedia">
                {keyName === "website" ? <div className="tk-beam-card w-full max-w-[540px] shadow-[0_24px_60px_rgba(7,27,67,0.12)]">
                  <div className="rounded-[18px] overflow-hidden bg-white p-2">
                    <div className="px-3 py-1.5 mb-2 bg-tk-mist rounded-lg flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-tk-red" /><span className="w-2 h-2 rounded-full bg-amber-400" /><span className="w-2 h-2 rounded-full bg-emerald-400" /><span className="ml-2 text-[10px] font-semibold text-tk-muted">{title}</span></div>
                    <SafeImage src={images[0] ?? PUBLIC_PRODUCT_MEDIA_FALLBACK} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt={title} className="w-full h-[270px] object-cover object-top rounded-xl" />
                  </div>
                </div> : <div className="flex items-center justify-center gap-4">
                  <div className="p-1.5 rounded-[26px] bg-white border border-tk-line shadow-xl -rotate-3 hover:rotate-0 transition-transform duration-500"><SafeImage src={images[0] ?? PUBLIC_PRODUCT_MEDIA_FALLBACK} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt={title} className="h-[310px] w-auto rounded-[20px]" /></div>
                  {images[1] && <div className="hidden sm:block p-1.5 rounded-[26px] bg-white border border-tk-line shadow-xl rotate-3 hover:rotate-0 transition-transform duration-500"><SafeImage src={images[1]} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt={`${title} · màn hình thứ hai`} className="h-[280px] w-auto rounded-[20px]" /></div>}
                </div>}
              </div>
            </div>
          </div>
        </section>

        <section className="max-w-7xl mx-auto px-6 py-16 grid lg:grid-cols-12 gap-12 items-start" id="pd-overview">
          <div className="lg:col-span-7 space-y-5">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue flex items-center gap-2"><span className="w-5 h-[2px] bg-tk-red" />Giới Thiệu Sản Phẩm</p>
            <h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy leading-tight">{preset?.overview ?? title}</h2>
            {body.map((paragraph, index) => <p key={index} className="text-tk-muted text-base leading-relaxed">{paragraph}</p>)}
            {keyName === "hdschool" && product.code && <p id="detailOverviewSub" className="text-tk-muted text-sm leading-relaxed">Mã sản phẩm: {product.code}</p>}
          </div>
          <aside className="lg:col-span-5 rounded-3xl bg-tk-mist border border-tk-line p-7 space-y-4">
            <span className="text-[11px] font-bold uppercase tracking-[0.14em] text-tk-red">Phù hợp dành cho</span>
            <div className="space-y-3" id="detailAudience">
              {audience.map(([name, description], index) => <article key={name} className="p-4 rounded-2xl bg-white border border-tk-line flex gap-3.5 items-start"><span className={`w-8 h-8 shrink-0 rounded-full ${index % 2 === 0 ? "bg-tk-blue-soft text-tk-blue" : "bg-tk-red-soft text-tk-red"} font-extrabold text-xs grid place-items-center`}>{String(index + 1).padStart(2, "0")}</span><div><h3 className="text-sm font-extrabold text-tk-navy">{name}</h3><p className="text-xs text-tk-muted mt-0.5 leading-relaxed">{description}</p></div></article>)}
            </div>
          </aside>
        </section>

        {keyName === "website" && <section className="bg-tk-mist border-y border-tk-line py-20" id="pd-capabilities">
          <div className="max-w-7xl mx-auto px-6">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-12"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2 flex items-center gap-2"><span className="w-5 h-[2px] bg-tk-blue" />Các Chức Năng Chính</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Hỗ trợ công việc trong từng bước</h2></div><span className="text-xs font-semibold text-tk-muted">{capabilities.length} hạng mục</span></div>
            <div id="detailCapabilities" className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">{capabilities.map((item, index) => <article key={item.id ?? item.title ?? index} className="group p-6 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-lg transition-all hover:-translate-y-1 flex flex-col"><div className="flex items-center justify-between mb-4"><span className={`w-11 h-11 rounded-xl ${index % 2 === 0 ? "bg-tk-blue-soft text-tk-blue" : "bg-tk-red-soft text-tk-red"} grid place-items-center text-xl`}>{item.photo ? <SafeImage src={publicImagePath(item.photo, "photo")} fallbackSrc={PUBLIC_PRODUCT_IMAGE_FALLBACK} alt="" className="w-7 h-7 object-contain" /> : "✦"}</span><span className="text-[11px] font-bold text-slate-400">{String(index + 1).padStart(2, "0")}</span></div><h3 className="text-base font-extrabold text-tk-navy mb-2">{cleanProductText(item.title)}</h3>{item.description && <p className="text-xs text-tk-muted leading-relaxed">{cleanProductText(item.description)}</p>}</article>)}</div>
          </div>
        </section>}

        <section className="max-w-7xl mx-auto px-6 py-20" id="pd-gallery">
          <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Giao Diện Thực Tế</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Một trải nghiệm rõ ràng, liền mạch</h2></div><span className="text-xs font-semibold text-tk-muted">Bấm vào từng ảnh để phóng to</span></div>
          <div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-6" id="detailGallery">
            {images.map((src, index) => {
              const caption = keyName === "website" ? (index === 0 ? "Giao diện Website 01" : "Giao diện Website Quản Lý Trường Học") : title;
              return <button key={src} type="button" onClick={() => setLightboxIndex(index)} className="tk-reveal is-in text-left cursor-zoom-in rounded-2xl border border-tk-line bg-white overflow-hidden shadow-sm hover:shadow-xl transition group" aria-label={`Phóng to ${caption}, ảnh ${index + 1}`}><span className="h-[300px] bg-tk-mist p-3 flex items-center justify-center overflow-hidden"><SafeImage src={src} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt={caption} className="h-full max-w-full object-contain rounded-xl group-hover:scale-[1.03] transition-transform duration-500" loading="lazy" /></span><span className="block px-4 py-3 text-sm font-bold text-tk-navy">{caption}{keyName !== "website" && <span className="text-tk-muted font-medium"> / {String(index + 1).padStart(2, "0")}</span>}</span></button>;
            })}
          </div>
        </section>

        {keyName === "website" && <section className="bg-white border-t border-tk-line py-20" id="pd-highlights">
          <div className="max-w-7xl mx-auto px-6"><div className="max-w-2xl mb-12"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2 flex items-center gap-2"><span className="w-5 h-[2px] bg-tk-blue" />Tính Năng Nổi Bật</p><h2 id="detailHighlightHeading" className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Những điểm nổi bật của {title}</h2></div>
            <div id="detailHighlights" className="grid md:grid-cols-2 gap-x-12 border-t border-tk-line">{highlights.map((item, index) => <article key={item.id ?? item.title ?? index} className="flex gap-4 border-b border-tk-line py-5"><span className="text-sm font-extrabold text-tk-red">{String(index + 1).padStart(2, "0")}</span><div>{item.photo && <SafeImage src={publicImagePath(item.photo, "photo")} fallbackSrc={PUBLIC_PRODUCT_IMAGE_FALLBACK} alt="" className="mb-3 h-16 w-16 rounded-xl object-cover" loading="lazy" />}<h3 className="font-bold text-tk-navy">{cleanProductText(item.title)}</h3></div></article>)}</div>
          </div>
        </section>}

        <section className="bg-tk-mist border-y border-tk-line py-20" id="pd-benefits">
          <div className="max-w-7xl mx-auto px-6 grid lg:grid-cols-12 gap-12 items-center"><div className="lg:col-span-6 space-y-6"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2 flex items-center gap-2"><span className="w-5 h-[2px] bg-tk-red" />Giá Trị Mang Lại</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy leading-tight">Hỗ trợ nhà trường tập trung vào điều cốt lõi</h2></div>
              <div id="detailBenefits" className="grid sm:grid-cols-2 gap-4">{benefits.map((item, index) => <article key={item.id ?? item.title ?? index} className={`p-4 rounded-2xl bg-white border border-tk-line${benefits.length === 3 && index === 2 ? " sm:col-span-2" : ""}`}><span className="text-xs font-extrabold text-tk-blue">{String(index + 1).padStart(2, "0")}</span><h3 className="mt-2 text-sm font-extrabold text-tk-navy">{cleanProductText(item.title)}</h3>{item.description && <p className="mt-1 text-xs leading-relaxed text-tk-muted">{cleanProductText(item.description)}</p>}</article>)}</div>
            </div><div id="detailBenefitMedia" className="lg:col-span-6 flex justify-center"><div className="tk-beam-card w-full max-w-[500px]"><SafeImage src={images[0] ?? PUBLIC_PRODUCT_MEDIA_FALLBACK} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt={title} className="w-full h-[320px] object-contain rounded-[18px] bg-white p-3" loading="lazy" /></div></div>
          </div>
        </section>

        <section className="max-w-7xl mx-auto px-6 py-20">
          <div className="text-center max-w-2xl mx-auto mb-12"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Luồng Vận Hành</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Bắt đầu triển khai dễ dàng</h2></div>
          <div id="detailWorkflow" className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5">{workflow.map(([stepTitle, description], index) => <article key={stepTitle} className="p-5 rounded-2xl bg-white border border-tk-line"><span className="text-xs font-extrabold text-tk-red">{String(index + 1).padStart(2, "0")}</span><h3 className="mt-3 font-extrabold text-tk-navy">{stepTitle}</h3><p className="mt-2 text-xs leading-relaxed text-tk-muted">{description}</p></article>)}</div>
        </section>

        <section id="pd-guides" className="bg-tk-mist border-y border-tk-line py-20">
          <div className="max-w-7xl mx-auto px-6 grid lg:grid-cols-12 gap-12"><div className="lg:col-span-6 space-y-6"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Bắt Đầu Sử Dụng</p><h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy">Tài liệu hướng dẫn</h2></div>
              <div id="detailGuides" className="space-y-3">{resources.filter((resource) => resource.kind === "pdf" || resource.kind === "word").map((resource) => <a key={resource.url} href={resource.url} target="_blank" rel="noopener noreferrer" className="group flex items-center gap-4 p-4 rounded-2xl bg-white border border-tk-line hover:shadow-md transition"><span className={`w-11 h-11 shrink-0 rounded-xl ${resource.kind === "pdf" ? "text-tk-red bg-tk-red-soft" : "text-tk-blue bg-tk-blue-soft"} grid place-items-center`} aria-hidden="true"><svg viewBox="0 0 24 24" className="w-6 h-6" fill="none"><path d="M6 3.5h8l4 4v13H6z" stroke="currentColor" strokeWidth="1.7" strokeLinejoin="round"/><path d="M14 3.8v4h4M8.5 12h7M8.5 15h7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round"/></svg></span><span className="flex-1 min-w-0"><small className={`block text-[10px] font-bold uppercase tracking-widest ${resource.kind === "pdf" ? "text-tk-red" : "text-tk-blue"}`}>{resource.typeLabel}</small><strong className="mt-1 block text-sm text-tk-navy">{resource.title}</strong></span><b className={`shrink-0 ${resource.kind === "pdf" ? "text-tk-red" : "text-tk-blue"}`} aria-hidden="true">↗</b></a>)}
                {guides.map((guide, index) => <a key={`${guide.title}-${index}`} href={guide.href} className="group flex items-center gap-4 p-4 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-md transition"><span className="w-10 h-10 rounded-xl bg-tk-blue-soft text-tk-blue grid place-items-center font-extrabold">{String(index + 1).padStart(2, "0")}</span><span className="flex-1"><small className="block text-[10px] font-bold uppercase tracking-widest text-tk-muted">Hướng dẫn</small><strong className="mt-1 block text-sm text-tk-navy">{guide.title}</strong></span><b className="text-tk-blue">→</b></a>)}
              </div></div>
            <div className="lg:col-span-6 space-y-6"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Video Trải Nghiệm</p><h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy">Xem thao tác trực quan</h2></div>
              <div id="detailVideos" className="grid sm:grid-cols-2 gap-4">{videos.length ? videos.map((video, index) => <button key={`${video.url}-${index}`} type="button" onClick={() => setVideoIndex(index)} className="group block w-full text-left overflow-hidden rounded-2xl border border-tk-line bg-white hover:shadow-lg transition cursor-pointer"><span className="relative block aspect-video overflow-hidden bg-tk-mist"><SafeImage src={video.poster} fallbackSrc={PUBLIC_VIDEO_IMAGE_FALLBACK} alt={video.title} className="h-full w-full object-cover group-hover:scale-105 transition duration-500" loading="lazy" /><span className={`absolute inset-0 grid place-items-center ${video.source === "resource" ? "bg-tk-navy/10" : ""}`}><span className={`${video.source === "resource" ? "w-12 h-12 shadow-lg" : "w-11 h-11"} rounded-full bg-tk-red text-white grid place-items-center`} aria-hidden="true">{video.source === "resource" ? <svg viewBox="0 0 24 24" className="w-6 h-6" fill="currentColor"><path d="M8 5.8c0-.8.9-1.3 1.6-.8l9.1 5.2a.9.9 0 0 1 0 1.6l-9.1 5.2A.9.9 0 0 1 8 16.2z"/></svg> : "▶"}</span></span></span>{video.source === "resource" ? <span className="block p-3"><small className="block text-[10px] font-bold uppercase tracking-widest text-tk-red">{video.typeLabel}</small><strong className="mt-1 block text-sm text-tk-navy">{video.title}</strong><span className="mt-2 block text-xs font-bold text-tk-blue">Xem video ↗</span></span> : <strong className="block p-3 text-xs text-tk-navy">{video.title}</strong>}</button>) : <div className="sm:col-span-2 rounded-2xl border border-dashed border-tk-line bg-white p-8 text-center"><p className="text-sm font-bold text-tk-navy">Video trải nghiệm đang được cập nhật</p><p className="mt-1 text-xs text-tk-muted">TITKUL sẽ bổ sung video hướng dẫn sử dụng tại đây.</p></div>}</div>
            </div>
          </div>
        </section>

        {faqs.length > 0 && <section id="pd-faq" className="max-w-4xl mx-auto px-6 py-20"><div className="text-center mb-10 space-y-2"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Hỏi Đáp Thường Gặp</p><h2 className="tk-sec-title text-3xl font-extrabold text-tk-navy">Giải đáp nhanh trước khi triển khai</h2></div>
          <div id="detailFaqs" className="space-y-3">{faqs.map(([question, answer], index) => { const isOpen = openFaqs.includes(index); return <div key={question} className="rounded-2xl border border-tk-line bg-white overflow-hidden"><button type="button" className="w-full px-6 py-4 text-left flex items-center justify-between gap-4 cursor-pointer hover:bg-tk-mist/60 transition" aria-expanded={isOpen} onClick={() => setOpenFaqs((current) => current.includes(index) ? current.filter((item) => item !== index) : [...current, index])}><span className="text-sm font-extrabold text-tk-navy">{question}</span><span className="shrink-0 w-7 h-7 rounded-full bg-tk-blue-soft text-tk-blue grid place-items-center text-sm font-bold transition-transform">{isOpen ? "−" : "+"}</span></button>{isOpen && <div className="px-6 pb-5 text-sm text-tk-muted leading-relaxed">{answer}</div>}</div>; })}</div>
        </section>}

        <section className="bg-tk-mist border-t border-tk-line py-20"><div className="max-w-7xl mx-auto px-6"><div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Hệ Sinh Thái Liên Kết</p><h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy">Kết hợp mượt mà với sản phẩm khác</h2></div><a href="/san-pham" className="text-sm font-bold text-tk-blue hover:text-tk-red transition">Tất cả sản phẩm →</a></div>
            <div className="grid md:grid-cols-3 gap-6" id="detailRelated">{productPresets.filter((item) => item.key !== keyName).map((item) => <a key={item.key} href={item.href} className="group text-left p-5 rounded-2xl bg-white border border-tk-line hover:border-tk-blue/50 hover:shadow-lg transition flex flex-col"><div className="h-44 rounded-xl bg-tk-mist border border-slate-100 p-3 flex items-center justify-center mb-4 overflow-hidden"><SafeImage src={item.images[0]} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt={item.shortName} className="h-full w-auto object-contain rounded-lg group-hover:scale-105 transition-transform duration-500" loading="lazy" /></div><span className="text-[10px] font-bold uppercase tracking-widest text-tk-blue">TITKUL · {item.badge}</span><h3 className="text-lg font-extrabold text-tk-navy mt-1">{item.shortName}</h3><span className="mt-3 text-xs font-bold text-tk-blue group-hover:text-tk-red transition">Xem trang giới thiệu →</span></a>)}</div>
          </div>
        </section>

        <section className="bg-white border-t border-tk-line py-16"><div className="max-w-5xl mx-auto px-6 text-center space-y-5"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Tư Vấn &amp; Demo Trực Tiếp</p><h2 id="detailCtaTitle" className="text-3xl sm:text-4xl font-extrabold text-tk-navy">Trải nghiệm {title} cùng đội ngũ TITKUL</h2><p className="text-tk-muted max-w-2xl mx-auto">Để lại thông tin để TITKUL chuẩn bị buổi giới thiệu trực tiếp phù hợp với quy mô và nhu cầu của nhà trường.</p><div className="flex flex-wrap justify-center gap-3"><a href="/lien-he" className="px-8 py-3.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm shadow-lg transition">Đăng ký demo sản phẩm ↗</a><a href="/case-study" className="px-7 py-3.5 rounded-full border border-tk-line hover:border-tk-red text-tk-navy font-bold text-sm transition">Xem hoạt động offline</a></div></div></section>
      </main>
      {lightboxIndex !== null && <div className="fixed inset-0 z-[210] flex items-center justify-center bg-tk-navy/80 backdrop-blur-md p-4 sm:p-6" role="dialog" aria-modal="true" aria-label="Ảnh phóng to" onClick={(event) => { if (event.target === event.currentTarget) setLightboxIndex(null); }}><div className="relative max-w-5xl w-full rounded-3xl bg-white p-3 shadow-2xl"><button type="button" aria-label="Đóng ảnh" onClick={() => setLightboxIndex(null)} className="absolute -top-3 -right-3 z-10 w-10 h-10 rounded-full bg-white text-tk-navy shadow-lg text-xl hover:bg-tk-red hover:text-white transition">×</button><SafeImage src={images[lightboxIndex] ?? PUBLIC_PRODUCT_MEDIA_FALLBACK} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt={keyName === "website" ? "Giao diện Website Quản Lý Trường Học" : title} className="w-full max-h-[76vh] object-contain rounded-2xl bg-tk-mist" /><p className="px-3 pt-3 pb-1 text-center text-sm font-bold text-tk-navy">{keyName === "website" ? "Giao diện Website" : title}</p></div></div>}
      {videoIndex !== null && <div className="fixed inset-0 z-[220] flex items-center justify-center bg-tk-navy/80 backdrop-blur-md p-4" role="dialog" aria-modal="true" aria-label={videos[videoIndex]?.title ?? "Video"} onClick={(event) => { if (event.target === event.currentTarget) setVideoIndex(null); }}><div className="relative max-w-5xl w-full rounded-3xl bg-white p-3 shadow-2xl"><button type="button" aria-label="Đóng video" onClick={() => setVideoIndex(null)} className="absolute -top-3 -right-3 z-10 w-10 h-10 rounded-full bg-white text-tk-navy shadow-lg text-xl hover:bg-tk-red hover:text-white transition">×</button><div className="relative aspect-video overflow-hidden rounded-2xl bg-black">{youtubeEmbedUrl(videos[videoIndex]?.url ?? "") ? <iframe className="absolute inset-0 h-full w-full" src={youtubeEmbedUrl(videos[videoIndex]?.url ?? "") ?? undefined} title={videos[videoIndex]?.title ?? title} allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowFullScreen /> : drivePreviewUrl(videos[videoIndex]?.url ?? "") ? <iframe className="absolute inset-0 h-full w-full" src={drivePreviewUrl(videos[videoIndex]?.url ?? "") ?? undefined} title={videos[videoIndex]?.title ?? title} allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowFullScreen /> : isVideoFile(videos[videoIndex]?.url ?? "") ? <video className="absolute inset-0 h-full w-full bg-black object-contain" src={videos[videoIndex]?.url} controls autoPlay playsInline /> : <><SafeImage src={videos[videoIndex]?.poster ?? PUBLIC_VIDEO_IMAGE_FALLBACK} fallbackSrc={PUBLIC_VIDEO_IMAGE_FALLBACK} alt="" className="w-full h-full object-cover" /><div className="absolute inset-0 grid place-items-center bg-tk-navy/20"><span className="rounded-full bg-tk-red px-6 py-3 text-sm font-bold text-white">Video chưa khả dụng</span></div></>}</div><p className="px-3 pt-3 pb-1 text-center text-sm font-bold text-tk-navy">{videos[videoIndex]?.title}</p></div></div>}
      <SiteFooter />
    </>
  );
}

"use client";

import { useEffect, useState } from "react";
import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { CompanyStoryHomeSection } from "./CompanyStoryHomeSection";
import { SchoolWorkflowHomeSection } from "./SchoolWorkflowHomeSection";
import type { PublicHome, PublicProduct, PublicStaticPage } from "@/lib/publicApi";
import { mediaUrl } from "@/lib/publicApi";
import { cleanProductText } from "@/lib/productCatalog";

type Card = { key: string; title: string; cardTitle: string; badge: string; description: string; href: string; images: string[] };

const showcaseSlides = [
  { title: "Website Quản Lý Trường Học", badge: "Desktop Web", description: "Cổng điều hành tổng thể dành cho nhà trường.", image: "/assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg" },
  { title: "Ứng dụng HDSchool", badge: "Mobile App", description: "Ứng dụng hỗ trợ kết nối gia đình với nhà trường.", image: "/assets/images/titkul/section-4/hd-school/hd-school-01.jpeg" },
  { title: "Ứng dụng H2School", badge: "Mobile App", description: "Giải pháp cho trường mầm non.", image: "/assets/images/titkul/section-4/h2school/h2school-landing-01.png" },
  { title: "TITKUL Zalo MiniApp", badge: "Zalo MiniApp", description: "Tiện ích học đường mở trực tiếp trên Zalo.", image: "/assets/images/titkul/section-4/miniapp/miniapp-new-01.webp" },
  { title: "Ngày hội Chuyển đổi số · 10/10/2026", badge: "Offline thực tế", description: "TITKUL tham gia và đồng hành cùng trường học, đối tác và cộng đồng.", image: "/assets/images/titkul/practical/digital-transformation-event.png" },
  { title: "Tập huấn giáo viên trực tiếp", badge: "Offline thực tế", description: "Hướng dẫn thao tác cùng thầy cô tại trường.", image: "/assets/images/titkul/practical/school-training.png" },
];

const catalogPresets = [
  { key: "website", title: "Website Quản Lý Trường Học", badge: "Desktop Web", description: "Cổng điều hành tổng thể dành cho Ban Giám Hiệu, giáo viên và bộ phận bếp bán trú trên trình duyệt.", match: ["website", "web quản lý", "web quan ly", "cổng quản lý", "cong quan ly"], images: ["/assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg"] },
  { key: "hdschool", title: "Ứng dụng HDSchool", badge: "Mobile App", description: "Ứng dụng di động giúp phụ huynh theo dõi điểm danh, báo bài, bảng điểm và gửi đơn nghỉ phép nhanh chóng.", match: ["hdschool"], images: ["/assets/images/titkul/section-4/hd-school/hd-school-01.jpeg", "/assets/images/titkul/section-4/hd-school/hd-school-02.webp"] },
  { key: "h2school", title: "Ứng dụng H2School", badge: "Mobile App", description: "Nền tảng thân thiện cho khối mầm non với luồng theo dõi tăng trưởng, duyệt đơn và điểm danh giáo viên.", match: ["h2school"], images: ["/assets/images/titkul/section-4/h2school/h2school-landing-01.png", "/assets/images/titkul/section-4/h2school/h2school-landing-02.png"] },
  { key: "miniapp", title: "TITKUL Zalo MiniApp", badge: "Zalo MiniApp", description: "Mở trực tiếp trên Zalo không cần cài đặt thêm ứng dụng để xem thực đơn tuần, sổ bé ngoan và chỉ số BMI.", match: ["miniapp", "mini app", "zalo"], images: ["/assets/images/titkul/section-4/miniapp/miniapp-new-01.webp", "/assets/images/titkul/section-4/miniapp/miniapp-new-02.png"] },
];

function productCards(products: PublicProduct[]): Card[] {
  const used = new Set<number>();
  return catalogPresets.map((preset) => {
    const index = products.findIndex((item, itemIndex) => !used.has(itemIndex) && preset.match.some((term) => `${item.title} ${item.slug_vi}`.toLowerCase().includes(term)));
    const match = index >= 0 ? products[index] : undefined;
    if (index >= 0) used.add(index);
    return {
      key: preset.key,
      title: match?.title || preset.title,
      cardTitle: preset.title,
      badge: preset.badge,
      description: cleanProductText(match?.summary) || preset.description,
      href: match?.slug_vi ? `/${match.slug_vi}` : `/san-pham?detail=${encodeURIComponent(preset.key)}`,
      images: preset.images.map(mediaUrl),
    };
  });
}

function Showcase({ open, onClose, initialIndex }: { open: boolean; onClose: () => void; initialIndex: number }) {
  const [active, setActive] = useState(initialIndex);
  useEffect(() => {
    if (!open) return;
    setActive(initialIndex);
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
      if (event.key === "ArrowLeft") setActive((index) => (index - 1 + showcaseSlides.length) % showcaseSlides.length);
      if (event.key === "ArrowRight") setActive((index) => (index + 1) % showcaseSlides.length);
    };
    window.addEventListener("keydown", onKey);
    document.body.classList.add("site-modal-open");
    return () => { window.removeEventListener("keydown", onKey); document.body.classList.remove("site-modal-open"); };
  }, [open, onClose, initialIndex]);
  const step = (delta: number) => setActive((index) => (index + delta + showcaseSlides.length) % showcaseSlides.length);
  if (!open) return null;
  const previous = (active - 1 + showcaseSlides.length) % showcaseSlides.length;
  const next = (active + 1) % showcaseSlides.length;
  return (
    <div className="tk-showcase-dialog fixed inset-0 z-[200] flex items-center justify-center bg-tk-navy/75 backdrop-blur-md p-4 sm:p-6" role="dialog" aria-modal="true" aria-labelledby="cfHeading" onClick={(event) => { if (event.target === event.currentTarget) onClose(); }}>
      <button type="button" aria-label="Đóng trình chiếu" onClick={onClose} className="absolute top-5 right-5 sm:top-6 sm:right-6 w-11 h-11 rounded-full bg-white text-tk-navy shadow-lg text-xl hover:bg-tk-red hover:text-white transition">×</button>
      <div className="w-full max-w-6xl space-y-5 sm:space-y-6">
        <div className="text-center text-white space-y-1"><p className="text-[11px] font-bold uppercase tracking-[0.2em] text-sky-200">TITKUL · Trải nghiệm thực tế</p><h2 id="cfHeading" className="text-2xl sm:text-3xl font-extrabold">Xoay &amp; khám phá hệ sinh thái</h2></div>
        <div className="tk-coverflow-stage relative h-[400px] sm:h-[440px]" id="cfStage">
          {showcaseSlides.map((slide, index) => {
            const isActive = index === active;
            const isPrevious = index === previous;
            const isNext = index === next;
            const position = isActive ? "is-active" : isPrevious ? "is-prev" : isNext ? "is-next" : "";
            const moveTo = isPrevious ? active - 1 : isNext ? active + 1 : active;
            return <article key={slide.title} className={`tk-cf-slide rounded-3xl overflow-hidden bg-white border border-tk-line shadow-[0_24px_70px_rgba(7,27,67,0.22)] ${position}`} data-cf-idx={index} role={isActive ? undefined : "button"} tabIndex={isActive ? -1 : 0} aria-label={isActive ? slide.title : `Chuyển tới ${slide.title}`} aria-hidden={!isActive && !isPrevious && !isNext} onClick={() => !isActive && setActive((moveTo + showcaseSlides.length) % showcaseSlides.length)} onKeyDown={(event) => { if (!isActive && (event.key === "Enter" || event.key === " ")) { event.preventDefault(); setActive((moveTo + showcaseSlides.length) % showcaseSlides.length); } }}>
              <div className="px-5 py-3.5 flex items-center justify-between border-b border-tk-line"><span className="text-[11px] font-bold uppercase tracking-widest text-tk-blue">{slide.badge}</span><span className="text-xs font-bold text-tk-muted">{String(index + 1).padStart(2, "0")} / {String(showcaseSlides.length).padStart(2, "0")}</span></div>
              <div className="p-4 flex items-center justify-center bg-tk-mist h-[240px] sm:h-[280px]"><img src={slide.image} alt={slide.title} className="max-h-full w-auto max-w-full object-contain rounded-xl shadow" /></div>
              <div className="p-4 sm:p-5 text-center"><h3 className="text-lg font-extrabold text-tk-navy">{slide.title}</h3><p className="text-xs text-tk-muted mt-1">{slide.description}</p></div>
            </article>;
          })}
        </div>
        <div className="tk-showcase-controls relative z-40 flex items-center justify-center gap-4"><button type="button" aria-label="Ảnh trước" onClick={() => step(-1)} className="w-11 h-11 rounded-full bg-white text-tk-navy shadow-lg text-lg hover:bg-tk-blue hover:text-white transition">←</button><div className="flex items-center gap-2" aria-label="Chọn ảnh">{showcaseSlides.map((slide, index) => <button key={slide.title} type="button" aria-label={`Hiện ảnh ${index + 1}`} aria-current={index === active} onClick={() => setActive(index)} className={`h-2.5 rounded-full transition cursor-pointer ${index === active ? "w-8 bg-tk-red" : "w-2.5 bg-white/55 hover:bg-white"}`} />)}</div><button type="button" aria-label="Ảnh tiếp theo" onClick={() => step(1)} className="w-11 h-11 rounded-full bg-white text-tk-navy shadow-lg text-lg hover:bg-tk-blue hover:text-white transition">→</button></div>
      </div>
    </div>
  );
}

export function RebuildHomePage({ data, about }: { data: PublicHome | null; about: PublicStaticPage["item"] | null }) {
  const cards = productCards(data?.products ?? []);
  const [openShowcase, setOpenShowcase] = useState(false);
  const [showcaseIndex, setShowcaseIndex] = useState(0);
  const openShowcaseAt = (index: number) => {
    setShowcaseIndex(index);
    setOpenShowcase(true);
  };
  useEffect(() => {
    const revealItems = Array.from(document.querySelectorAll<HTMLElement>(".tk-current-home .tk-reveal"));
    if (!("IntersectionObserver" in window)) {
      revealItems.forEach((item) => item.classList.add("is-in"));
      return;
    }
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) {
          entry.target.classList.add("is-in");
          observer.unobserve(entry.target);
        }
      }
    }, { rootMargin: "0px 0px -48px 0px", threshold: 0.08 });
    revealItems.forEach((item) => observer.observe(item));
    return () => observer.disconnect();
  }, []);
  return <><RebuildHeader /><main data-view="home" className="tk-current-home bg-white">
    <section className="relative overflow-hidden bg-white tk-grid-light"><div className="absolute -top-28 right-0 w-[440px] h-[440px] rounded-full bg-tk-blue/6 blur-[100px] tk-orb-drift pointer-events-none" /><div className="absolute bottom-0 -left-24 w-[360px] h-[360px] rounded-full bg-tk-red/5 blur-[100px] tk-orb-drift pointer-events-none" />
      <div className="tk-home-hero-grid relative z-10 max-w-7xl mx-auto px-6 py-16 lg:py-24 grid lg:grid-cols-12 gap-12 items-center"><div className="tk-home-hero-copy lg:col-span-6 space-y-6"><div className="inline-flex items-center gap-2.5 px-3.5 py-1.5 rounded-full bg-white border border-tk-line shadow-sm text-[11px] font-bold tracking-[0.14em] uppercase text-tk-navy"><span className="relative flex h-2 w-2"><span className="tk-pulse-ring absolute inset-0 rounded-full bg-tk-red" /><span className="relative inline-flex rounded-full h-2 w-2 bg-tk-red" /></span><span>TITKUL · Phần Mềm Ứng Dụng AI &amp; Chuyển Đổi Số</span></div><h1 className="tk-hero-title text-4xl sm:text-5xl lg:text-[58px] font-extrabold tracking-[-0.04em] leading-[1.06] text-tk-navy">Kết nối nhà trường<br /><span className="tk-text-shimmer">bằng công nghệ số</span></h1><p className="text-base sm:text-lg text-tk-muted leading-relaxed max-w-xl">Công ty Cổ Phần Titkul được thành lập năm 2020, chuyên về nghiên cứu &amp; sản xuất phần mềm ứng dụng trí tuệ nhân tạo phục vụ chuyển đổi số cho cơ quan, ban ngành và phát triển hệ thống quản lý trường học thông minh từ Mầm Non, Tiểu học đến THPT có kết nối vào cơ sở dữ liệu dùng chung của Sở GD &amp; ĐT Tp.HCM.</p><div className="flex flex-wrap items-center gap-3.5 pt-2"><a href="#ve-titkul" className="group inline-flex items-center gap-2.5 px-7 py-3.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm shadow-[0_12px_28px_rgba(18,103,204,0.24)] transition-all hover:-translate-y-0.5"><span>Giới thiệu TITKUL</span><span className="transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5">↓</span></a><a href="#products" className="inline-flex items-center gap-2 px-6 py-3.5 rounded-full bg-white border border-tk-line hover:border-tk-red text-tk-navy font-bold text-sm transition-all hover:-translate-y-0.5"><span className="text-tk-red">●</span><span>Xem hệ sinh thái</span></a></div></div>
        <div className="tk-home-hero-visual lg:col-span-6 relative flex items-center justify-center min-h-[380px] lg:min-h-[440px]"><div className="tk-orbit-stage relative w-[400px] h-[400px] flex items-center justify-center"><div className="tk-orbit-ring absolute inset-0 rounded-full border border-dashed border-tk-blue/25 tk-spin-slow">{["Web Quản Lý", "HDSchool", "H2School", "MiniApp"].map((name, index) => <button key={name} type="button" onClick={() => openShowcaseAt(index)} data-open-cf={index} className={`tk-orbit-node absolute ${["-top-4 left-1/2 -translate-x-1/2", "bottom-8 -left-5", "bottom-8 -right-4", "top-1/2 -right-7 -translate-y-1/2"][index]} px-3.5 py-1.5 rounded-full bg-white border border-tk-line shadow-md text-[11px] font-bold text-tk-navy hover:border-tk-blue transition cursor-pointer whitespace-nowrap flex items-center gap-1.5`}><span className={`w-1.5 h-1.5 rounded-full ${["bg-tk-blue", "bg-emerald-500", "bg-tk-red", "bg-amber-500"][index]}`} />{name}</button>)}</div><div className="absolute inset-9 rounded-full border border-tk-line tk-spin-rev pointer-events-none"><span className="absolute top-0 left-1/2 -translate-x-1/2 -translate-y-1/2 w-2.5 h-2.5 rounded-full bg-tk-red" /><span className="absolute bottom-0 left-1/2 -translate-x-1/2 translate-y-1/2 w-2 h-2 rounded-full bg-tk-blue" /></div><div data-tilt className="tk-tilt relative z-20 w-[300px] sm:w-[340px] tk-beam-card shadow-[0_24px_60px_rgba(7,27,67,0.12)] tk-float"><div className="rounded-[18px] overflow-hidden bg-white"><div className="px-3 py-2 bg-slate-50 border-b border-tk-line flex items-center gap-1.5"><span className="w-2 h-2 rounded-full bg-tk-red" /><span className="w-2 h-2 rounded-full bg-amber-400" /><span className="w-2 h-2 rounded-full bg-emerald-400" /><span className="ml-2 text-[10px] font-semibold text-tk-muted">TITKUL · Hệ thống quản lý trường học</span></div><img src="/assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg" alt="Màn hình đăng nhập Website Quản Lý Trường Học TITKUL" className="w-full h-[196px] object-cover object-center" /></div><div className="tk-tilt-shine" /></div><div className="absolute z-30 -bottom-2 -right-2 w-[96px] p-1 rounded-[18px] bg-white border border-tk-line shadow-[0_18px_40px_rgba(7,27,67,0.18)] tk-float-tilt"><img src="/assets/images/titkul/section-4/hd-school/hd-school-01.jpeg" alt="HDSchool" className="w-full rounded-[14px]" /></div></div></div>
      </div>
    </section>
    <div className="tk-marquee-wrap overflow-hidden bg-white border-y border-tk-line py-3.5"><div className="tk-marquee-track items-center gap-10 text-xs font-bold uppercase tracking-[0.16em] text-tk-muted whitespace-nowrap">{Array.from({ length: 2 }).flatMap((_, i) => ["Website Quản Lý Trường Học", "✦", "Ứng dụng HDSchool", "◆", "Ứng dụng H2School", "✦", "Zalo MiniApp Giáo Dục", "◆", "Kết nối CSDL Sở GD & ĐT Tp.HCM", "✦", "Phần mềm ứng dụng AI · Chuyển đổi số", "◆"].map((item, index) => <span key={`${i}-${index}`} className={item === "✦" ? "text-tk-red inline-block tk-spin-fast" : item === "◆" ? "text-tk-blue inline-block tk-spin-fast" : ""}>{item}</span>))}</div></div>
    <section className="tk-pad-sec py-20 bg-white" id="products"><div className="max-w-7xl mx-auto px-6"><div className="tk-reveal flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-10"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2 flex items-center gap-2"><span className="w-5 h-[2px] bg-tk-red" />Giải Pháp Tổng Quan</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy tracking-tight">Bốn nền tảng cốt lõi</h2></div><a href="/san-pham" className="text-sm font-bold text-tk-blue hover:text-tk-red transition">Khám phá chi tiết tất cả →</a></div>
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-5 data-content">{cards.map((item, index) => <article key={item.key} data-tilt className={`tk-reveal tk-tilt group ${item.key === "website" ? "tk-beam-card shadow-sm" : "rounded-2xl border border-tk-line bg-white shadow-sm"} hover:shadow-xl transition flex flex-col`}><div className="rounded-[18px] bg-white p-5 flex flex-col h-full"><div className="h-36 rounded-xl bg-tk-mist border border-slate-100 p-2 flex items-center justify-center gap-2 mb-4 overflow-hidden">{item.images.slice(0, 2).map((image) => <img key={image} src={image} alt={item.cardTitle} className="h-full w-auto max-w-[49%] object-contain rounded-lg shadow-sm group-hover:scale-105 transition-transform duration-500" loading="lazy" />)}</div><span className={`text-xs font-bold uppercase tracking-widest ${item.key === "h2school" ? "text-tk-red" : "text-tk-blue"}`}>{String(index + 1).padStart(2, "0")} · {item.badge}</span><h3 className="text-lg font-extrabold text-tk-navy mt-1">{item.cardTitle}</h3><p className="text-sm text-tk-muted mt-1 leading-relaxed flex-1">{item.description}</p><a href={item.href} className={`self-start mt-4 px-4 py-2 rounded-full ${item.key === "h2school" ? "bg-tk-red hover:bg-tk-navy" : "bg-tk-blue hover:bg-tk-blue-dark"} text-white text-sm font-bold transition`}>Xem trang giới thiệu →</a></div></article>)}</div>
      <div className="tk-reveal mt-10 p-7 sm:p-8 rounded-3xl bg-tk-mist border border-tk-line grid lg:grid-cols-12 gap-6 items-center"><div className="lg:col-span-4"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-1.5">Đôi Nét Về Cách Làm</p><h3 className="text-xl font-extrabold text-tk-navy leading-snug">Công nghệ đi cùng nhịp vận hành thực tế tại trường học</h3></div><div className="lg:col-span-8 space-y-2.5 text-sm text-tk-muted leading-relaxed"><p>Mỗi sản phẩm trong hệ sinh thái TITKUL được xây dựng nhằm giải quyết các công việc diễn ra hàng ngày tại trường học: quản lý chuyên cần, theo dõi sức khỏe và dinh dưỡng bán trú, cập nhật sổ bé ngoan và gửi thông báo rõ ràng tới gia đình.</p><p>Thay vì tách rời thành nhiều công cụ rời rạc, nhà trường có thể chọn đúng phân hệ phù hợp với quy mô hiện tại và mở rộng dần theo từng giai đoạn năm học.</p></div></div>
    </div></section>
    <SchoolWorkflowHomeSection />
    <CompanyStoryHomeSection about={about} />
    <section className="tk-pad-sec py-20 bg-tk-mist border-t border-tk-line"><div className="max-w-7xl mx-auto px-6"><div className="tk-reveal mb-10 max-w-2xl"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2 flex items-center gap-2"><span className="w-5 h-[2px] bg-tk-blue" />Khám Phá Thêm</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Sản phẩm, câu chuyện &amp; hướng dẫn</h2></div><div className="grid md:grid-cols-3 gap-6">{[{ href: "/case-study", image: "digital-transformation-event.png", badge: "Case Study", title: "Hợp tác thực tế & Offline", description: "Hình ảnh TITKUL đồng hành tại các ngày hội chuyển đổi số, tập huấn giáo viên và sự kiện tại trường.", action: "Xem hành trình thực tế →" }, { href: "/huong-dan-su-dung", image: "school-training.png", badge: "HDSD", title: "Hướng dẫn theo sản phẩm", description: "Tìm tài liệu theo sản phẩm và nhóm người sử dụng như Ban Giám Hiệu, giáo viên, phụ huynh và học sinh.", action: "Mở thư viện HDSD →" }, { href: "/tin-tuc", image: "school-training.png", badge: "Tin tức", title: "Tin tức & cập nhật mới", description: "Hoạt động nổi bật, hướng dẫn sử dụng và thông tin mới nhất từ đội ngũ TITKUL.", action: "Đọc tin mới nhất →" }].map((item) => <a key={item.href} href={item.href} data-tilt className="tk-reveal tk-tilt group rounded-2xl bg-white border border-tk-line overflow-hidden hover:shadow-xl transition flex flex-col"><div className="h-48 overflow-hidden relative"><img src={`/assets/images/titkul/practical/${item.image}`} alt={item.badge} className="w-full h-full object-cover group-hover:scale-105 transition-transform duration-700" /><span className="absolute top-3 left-3 px-2.5 py-1 rounded-full bg-white/95 text-tk-blue text-[10px] font-bold uppercase tracking-wider shadow-sm">{item.badge}</span></div><div className="p-6 flex-1 flex flex-col"><h3 className="text-lg font-extrabold text-tk-navy mb-2">{item.title}</h3><p className="text-sm text-tk-muted flex-1">{item.description}</p><span className="mt-4 text-sm font-bold text-tk-blue group-hover:text-tk-red transition">{item.action}</span></div></a>)}</div></div></section>
    <section className="py-16 bg-white border-t border-tk-line"><div className="max-w-7xl mx-auto px-6 flex flex-col md:flex-row items-start md:items-center justify-between gap-6"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Cùng bắt đầu</p><h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy">Đặt lịch trao đổi trực tiếp cùng đội ngũ TITKUL</h2></div><div className="flex flex-wrap gap-3"><button type="button" onClick={() => openShowcaseAt(0)} className="px-5 py-3 rounded-full border border-tk-line hover:border-tk-blue text-tk-navy text-sm font-bold transition cursor-pointer flex items-center gap-2"><span className="text-tk-red tk-spin-medium inline-block">✦</span>3D Showcase</button><a href="/lien-he" className="px-7 py-3 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white text-sm font-bold shadow-md transition">Liên hệ ngay ↗</a></div></div></section>
  </main><SiteFooter /><Showcase open={openShowcase} initialIndex={showcaseIndex} onClose={() => setOpenShowcase(false)} /></>;
}

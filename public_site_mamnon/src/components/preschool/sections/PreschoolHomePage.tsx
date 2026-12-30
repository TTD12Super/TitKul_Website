import React from "react";
import type { PublicArticle, PublicStaticPage, PublicVideo } from "@/lib/publicApi";
import type { GuideResource } from "@/components/GuideLibraryPage";
import { cleanProductText } from "@/lib/productCatalog";
import { OFFICIAL_TITKUL_INTRO_PARAGRAPHS } from "@/components/CompanyStoryHomeSection";
import { PUBLIC_NEWS_IMAGE_FALLBACK, SafeImage } from "@/components/SafeImage";
import {
  PRESCHOOL_PRODUCTS,
  PRESCHOOL_STAKEHOLDER_BENEFITS,
} from "@/preschool/preschoolCatalog";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { ScrollDepthStage } from "@/components/preschool/scenery/ScrollDepthStage";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";
import {
  StorybookLaptopMockup,
  StorybookPhoneMockup,
} from "@/components/preschool/product/DeviceMockups";
import { PreschoolVideoCinemaSection } from "@/components/preschool/sections/PreschoolVideoCinemaSection";
import { PreschoolOwlGuideSection } from "@/components/preschool/sections/PreschoolOwlGuideSection";
import { PreschoolContactMailboxForm } from "@/components/preschool/sections/PreschoolContactMailboxForm";

function resolveNewsImage(photo?: string): string {
  if (!photo) return "/assets/images/titkul/practical/school-training.png";
  if (/^(https?:)?\/\//i.test(photo) || photo.startsWith("/")) return photo;
  return `/upload/news/${photo.split("/").map(encodeURIComponent).join("/")}`;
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

export interface PreschoolHomePageProps {
  news: PublicArticle[];
  cases: PublicArticle[];
  videos: PublicVideo[];
  guides: GuideResource[];
  about: PublicStaticPage["item"] | null;
}

/**
 * TITKUL Mầm non — Interactive Children's Storybook Homepage
 * Continuous Nature Exploration Journey:
 *   TẦNG 1 (BẦU TRỜI): Hero (BG 01) → Giới thiệu TITKUL (BG 02)
 *   TẦNG 2 (MẶT ĐẤT): Sản phẩm Khu vườn công nghệ (BG 03) → Lợi ích Sân chơi (BG 04) → Khu rừng kể chuyện (BG 05)
 *   TẦNG 3 (LÒNG ĐẤT): Bảng tin · Rạp phim · Góc học tập Cú Mèo (BG 06) → Hòm thư Liên hệ & Ngôi làng Footer (BG 07)
 */
export function PreschoolHomePage({
  news,
  cases,
  videos,
  guides,
  about,
}: PreschoolHomePageProps) {
  const rawAboutBlocks = (about?.body ?? "")
    .replace(/<\s*br\s*\/?\s*>/gi, "\n")
    .replace(/<\s*\/(?:p|div|li|h[1-6]|section)\s*>/gi, "\n")
    .replace(/<\s*(?:p|div|li|h[1-6]|section)\b[^>]*>/gi, "\n")
    .replace(/<[^>]*>/g, " ")
    .split(/\n+/)
    .map(cleanProductText)
    .filter(Boolean);
  const cleanSummary = cleanProductText(about?.summary);
  const dedupedAboutBlocks =
    cleanSummary &&
    !rawAboutBlocks.some((b) => b === cleanSummary || b.startsWith(cleanSummary.slice(0, 60)))
      ? [cleanSummary, ...rawAboutBlocks]
      : rawAboutBlocks;
  const aboutParagraphs =
    dedupedAboutBlocks.length > 0
      ? dedupedAboutBlocks.slice(0, 3)
      : [...OFFICIAL_TITKUL_INTRO_PARAGRAPHS];

  const displayNews = news.slice(0, 3);

  const websiteProd = PRESCHOOL_PRODUCTS[0];
  const miniappProd = PRESCHOOL_PRODUCTS[1];
  const h2Prod = PRESCHOOL_PRODUCTS[2];

  return (
    <ScrollDepthStage>
    <div className="pk-world min-h-screen">
      {/* =====================================================================
       * TẦNG 1: BẦU TRỜI RỰC RỠ (LIVING SKY DIORAMA — RADIANT SUN & BIRD FLOCKS)
       * =================================================================== */}
      <SceneSection
        id="tang-bau-troi"
        bgKey="bg01_sky_hero"
        ariaLabel="Tầng Bầu trời: Mặt trời tỏa nắng & đàn chim bay lượn"
        className="min-h-[94svh] pb-20 sm:pb-28"
      >
        <PreschoolHeader />

        <div className="mx-auto max-w-7xl px-3.5 sm:px-6 pt-6 sm:pt-12 lg:pt-16">
          <div className="grid gap-8 lg:grid-cols-12 items-center">
            {/* Left ~48%: Open-Air Translucent Cloud Stage Panel so Sky & Birds stay vivid */}
            <div className="lg:col-span-6 min-w-0 space-y-4">
              <div className="rounded-[34px] border-[3.5px] border-white/95 bg-white/86 backdrop-blur-md p-5 sm:p-8 shadow-[0_20px_50px_rgba(14,72,126,0.18)]">
                <div className="inline-flex max-w-full items-center gap-1.5 rounded-full bg-[#e3f7ff] border-2 border-[#7fd6ff] px-3 py-1 text-[11px] sm:text-xs font-extrabold text-[#0b6cb8]">
                  <span className="truncate">🌈 TITKUL MẦM NON · HÀNH TRÌNH KHÁM PHÁ</span>
                </div>

                <h1 className="pk-sticker-title pk-h1-hero mt-4">
                  <span className="text-[#1267cc]">TitKul</span>{" "}
                  <span className="text-[#e06d06]">đồng hành</span>
                  <br />
                  <span className="text-[#1e8744]">của trường</span>{" "}
                  <span className="pk-crayon-underline text-[#d93b3b]">mầm non</span>
                </h1>

                <p className="pk-body-lead mt-4 font-semibold text-[#183b56]">
                  Cùng TITKUL kết nối nhà trường, giáo viên và phụ huynh, mang đến những trải nghiệm giáo dục gần gũi, tiện lợi và đầy yêu thương.
                </p>

                <div className="mt-6 flex flex-wrap items-center gap-3.5">
                  <PlayfulButton
                    href="#khu-vuon-san-pham"
                    variant="wood"
                    size="lg"
                    icon="wood-explore"
                  >
                    Khám phá sản phẩm
                  </PlayfulButton>
                  <PlayfulButton
                    href="/lien-he"
                    variant="candy-mango"
                    size="lg"
                    icon="phone"
                  >
                    Liên hệ tư vấn
                  </PlayfulButton>
                </div>

                {/* Verified capability pills */}
                <div className="mt-6 flex flex-wrap gap-2 pt-2 border-t-2 border-dashed border-[#d4eefc] text-xs font-extrabold text-[#183b56]">
                  <span className="rounded-full bg-[#fff4c4] px-3 py-1">⭐ Sổ bé ngoan điện tử</span>
                  <span className="rounded-full bg-[#e5f9d6] px-3 py-1">🥣 Thực đơn &amp; Dinh dưỡng BMI</span>
                  <span className="rounded-full bg-[#e5f6ff] px-3 py-1">📱 Mở ngay trên Zalo MiniApp</span>
                </div>
              </div>
            </div>

            {/* Right ~52%: Real Website Laptop + Real Zalo MiniApp Phone + Waving Bear on Cloud Meadow */}
            <div className="lg:col-span-6 relative pt-2 sm:pt-4">
              <div className="relative mx-auto max-w-[580px]">
                {/* Desktop Website Mầm non Mockup */}
                <StorybookLaptopMockup
                  src={websiteProd.images[0]}
                  alt="Giao diện Website Quản Lý Trường Mầm Non TITKUL thực tế"
                  caption="Website Quản Lý Trường Mầm Non · Dashboard BMI & Sổ Bé Ngoan"
                />

                {/* Overlapping MiniApp Phone Mockup + Waving Bear Mascot */}
                <div className="mt-4 sm:-mt-24 flex flex-col sm:flex-row items-center sm:items-end justify-between gap-3 px-1 sm:px-3 relative z-10">
                  <div className="flex items-center sm:items-end gap-2 rounded-3xl border-[3px] border-white bg-[#fff8e5]/95 px-3.5 py-2 shadow-[0_8px_20px_rgba(24,59,86,0.16)] max-w-full">
                    <AnimatedMascot id="bear" size={82} label="Gấu nhỏ TITKUL vẫy tay chào đón" />
                    <div className="pb-1 pr-1 min-w-0">
                      <span className="block text-[11px] font-extrabold uppercase text-[#b85200]">
                        Bạn đồng hành
                      </span>
                      <strong className="pk-display text-sm sm:text-base font-extrabold text-[#183b56]">
                        Dễ dùng cho Cô &amp; Mẹ!
                      </strong>
                    </div>
                  </div>

                  <StorybookPhoneMockup
                    src={miniappProd.images[0]}
                    alt="Giao diện TITKUL Zalo MiniApp dành cho phụ huynh mầm non"
                    badge="Zalo MiniApp"
                    className="shrink-0"
                  />
                </div>
              </div>
            </div>
          </div>

          {/* Cartoon Scroll-Down Journey Cue */}
          <div className="mt-10 text-center">
            <a
              href="#gioi-thieu-titkul"
              className="inline-flex min-h-[44px] items-center gap-2 rounded-full border-2 border-white bg-[#fff8e5]/95 px-5 py-2 text-xs sm:text-sm font-extrabold text-[#183b56] shadow-md transition hover:-translate-y-0.5"
            >
              <span>☁️ Cuộn xuống khám phá từ Bầu trời → Mặt đất → Lòng đất</span>
              <span aria-hidden="true" className="text-base text-[#e06d06]">↓</span>
            </a>
          </div>
        </div>
      </SceneSection>

      {/* Seamless Fluffy Cloud Transition */}
      <SceneTransition variant="sky-clouds" />

      {/* =====================================================================
       * SECTION 2 — GIỚI THIỆU TITKUL (GỘP TRỰC TIẾP VÀO TRANG CHỦ GIỐNG WEB CHÍNH)
       * =================================================================== */}
      <SceneSection
        id="gioi-thieu-titkul"
        bgKey="bg02_sky_about"
        ariaLabel="Giới thiệu Công ty Cổ Phần TITKUL"
        className="py-16 sm:py-24 scroll-mt-20"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-10">
          <div className="grid gap-10 lg:grid-cols-12 items-center">
            <div className="lg:col-span-7">
              <div className="pk-wood-frame">
                <div className="pk-wood-frame__paper p-6 sm:p-9 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5 rounded-full bg-[#ffe89e] px-3.5 py-1 text-xs font-extrabold text-[#5e371e]">
                      🏫 Giới thiệu TITKUL · Thành lập năm 2020
                    </span>
                    <span className="rounded-full bg-[#e3f7ff] px-3 py-1 text-xs font-extrabold text-[#0b6cb8]">
                      TP. Hồ Chí Minh
                    </span>
                  </div>

                  <h2 className="pk-sticker-title pk-h2-sec">
                    Công ty Cổ Phần <span className="text-[#1267cc]">TIT</span>
                    <span className="text-[#d92d20]">KUL</span>
                  </h2>

                  <div className="space-y-3 text-sm sm:text-base font-semibold leading-relaxed text-[#183b56]">
                    {aboutParagraphs.map((para, idx) => (
                      <p key={idx}>{para}</p>
                    ))}
                  </div>

                  {/* 4 Verified Company Facts (merged directly into Homepage like CompanyStoryHomeSection on main site) */}
                  <div className="grid gap-3 sm:grid-cols-2 pt-2">
                    <div className="rounded-2xl border-2 border-[#bddff5] bg-[#eef9ff] p-3.5">
                      <span className="block text-[11px] font-extrabold uppercase text-[#0b6cb8]">
                        Năm thành lập
                      </span>
                      <strong className="pk-display text-base font-extrabold text-[#183b56]">
                        2020
                      </strong>
                    </div>
                    <div className="rounded-2xl border-2 border-[#cbeab0] bg-[#f2fce8] p-3.5">
                      <span className="block text-[11px] font-extrabold uppercase text-[#1e7a3b]">
                        Chức năng kinh doanh chính
                      </span>
                      <strong className="pk-display text-base font-extrabold text-[#183b56]">
                        Phần mềm ứng dụng AI hỗ trợ quản lý dành cho cấp mầm non
                      </strong>
                    </div>
                    <div className="rounded-2xl border-2 border-[#f4cf8e] bg-[#fff5de] p-3.5">
                      <span className="block text-[11px] font-extrabold uppercase text-[#9c4200]">
                        Văn phòng trụ sở
                      </span>
                      <strong className="pk-display text-sm sm:text-base font-extrabold text-[#183b56]">
                        572/14B Âu Cơ, Phường Bảy Hiền, Tp.HCM
                      </strong>
                    </div>
                    <div className="rounded-2xl border-2 border-[#ffd0e3] bg-[#fff2f7] p-3.5">
                      <span className="block text-[11px] font-extrabold uppercase text-[#b52a64]">
                        Liên hệ chính thức
                      </span>
                      <strong className="pk-display text-sm sm:text-base font-extrabold text-[#183b56]">
                        (028) 7778.7972 · Hotline 094.242.9989
                      </strong>
                    </div>
                  </div>

                  <div className="flex flex-wrap items-center gap-3 pt-2">
                    <PlayfulButton href="#khu-vuon-san-pham" variant="wood" icon="wood-explore">
                      Khám phá Khu vườn Sản phẩm ↓
                    </PlayfulButton>
                    <PlayfulButton href="/van-ban-phap-ly" variant="cloud" icon="book">
                      Văn bản pháp lý
                    </PlayfulButton>
                  </div>
                </div>
              </div>
            </div>

            <div className="lg:col-span-5 space-y-5">
              <div className="relative mx-auto max-w-md">
                <div className="pk-sticker-card p-3.5 -rotate-2">
                  <span
                    aria-hidden="true"
                    className="pk-washi-tape bg-gradient-to-r from-[#ff81b5] to-[#ffb3d1]"
                  />
                  <div aria-hidden="true" className="h-52 sm:h-56 w-full rounded-2xl bg-[#eef9ff]" />
                  <p className="mt-2.5 px-2 text-center text-xs sm:text-sm font-extrabold text-[#183b56]">
                    📸 Đội ngũ TITKUL tập huấn trực tiếp cùng giáo viên tại trường
                  </p>
                </div>

                <div className="mt-4 flex items-center gap-3 rounded-3xl border-[3px] border-white bg-[#fffdf6]/95 p-3.5 shadow-lg rotate-1">
                  <div aria-hidden="true" className="h-20 w-28 shrink-0 rounded-2xl border-2 border-[#ffd83d] bg-[#fff8e5]" />
                  <div className="min-w-0 flex-1">
                    <span className="text-[11px] font-extrabold uppercase text-[#1e7a3b]">
                      Đồng hành tận nơi
                    </span>
                    <p className="text-xs sm:text-sm font-bold text-[#183b56]">
                      Lắng nghe quy trình đón trẻ, bán trú và chăm sóc bé thực tế tại đơn vị.
                    </p>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Tầm nhìn · Sứ mệnh · Giá trị cốt lõi (gộp trọn vẹn từ mục Giới thiệu của web chính) */}
          <div className="grid gap-5 md:grid-cols-3">
            {[
              {
                badge: "🌟 Tầm nhìn",
                title: "Hệ sinh thái chuyển đổi số thông minh",
                desc: "Phát triển phần mềm ứng dụng trí tuệ nhân tạo để hỗ trợ công việc quản lý và chăm sóc trẻ tại các trường mầm non.",
                bg: "#FFFDF7",
                badgeBg: "#E3F7FF",
                badgeColor: "#0B6CB8",
              },
              {
                badge: "🌱 Sứ mệnh",
                title: "Đồng hành chuyển đổi số ngành Giáo dục",
                desc: "Hỗ trợ trường mầm non quản lý chuyên cần, theo dõi sức khỏe và dinh dưỡng của trẻ, đồng thời giúp giáo viên cập nhật thông tin cho phụ huynh.",
                bg: "#FFFDF7",
                badgeBg: "#EAFBE7",
                badgeColor: "#1E7A3B",
              },
              {
                badge: "🤝 Giá trị cốt lõi",
                title: "Thông minh · Kết nối · Bền vững",
                desc: "Đổi mới công nghệ AI gắn liền thực tiễn nhà trường, mở rộng hệ sinh thái đối tác chiến lược vì hiệu quả chăm sóc, giảng dạy, học tập và quản trị.",
                bg: "#FFFDF7",
                badgeBg: "#FFF0D6",
                badgeColor: "#9C4200",
              },
            ].map((card) => (
              <article
                key={card.title}
                className="pk-storybook-card p-5 sm:p-6 space-y-2.5"
                style={{ backgroundColor: card.bg }}
              >
                <span
                  className="inline-block rounded-full px-3 py-1 text-xs font-extrabold"
                  style={{ backgroundColor: card.badgeBg, color: card.badgeColor }}
                >
                  {card.badge}
                </span>
                <h3 className="pk-display text-lg sm:text-xl font-extrabold text-[#183b56]">
                  {card.title}
                </h3>
                <p className="text-sm font-semibold leading-relaxed text-[#2e5370]">
                  {card.desc}
                </p>
              </article>
            ))}
          </div>
        </div>
      </SceneSection>

      {/* Seamless Sky-to-Meadow Picket Fence & Wildflower Hill Transition */}
      <SceneTransition variant="clouds-to-meadow" />

      {/* =====================================================================
       * TẦNG 2: MẶT ĐẤT XANH MƯỚT (MEADOW & FOREST REALM — BG 03, BG 04, BG 05)
       * SECTION 3 — SẢN PHẨM: KHU VƯỜN CÔNG NGHỆ (BG 03)
       * =================================================================== */}
      <SceneSection
        id="tang-mat-dat"
        bgKey="bg03_ground_products"
        ariaLabel="Tầng Mặt đất: Đồng cỏ đàn trâu, cô trò tới trường & Khu vườn công nghệ"
        className="pt-16 pb-52 sm:pt-24 sm:pb-60"
      >
        <div id="khu-vuon-san-pham" className="mx-auto max-w-7xl px-4 sm:px-6 scroll-mt-24">
          {/* Section Heading with Rabbit Mascot */}
          <div className="mx-auto max-w-3xl text-center space-y-3">
            <h2 className="pk-sticker-title pk-h2-sec">
              Hai ngôi nhà công nghệ <span className="text-[#1267cc]">dịu dàng</span> cho{" "}
              <span className="text-[#e06d06]">trường mầm non</span>
            </h2>
            <p className="mx-auto max-w-2xl rounded-2xl bg-[#fff8e5]/92 px-4 py-2 text-sm sm:text-base font-bold text-[#183b56] shadow-xs">
              Kết nối đồng bộ giữa cổng điều hành trên máy tính của Nhà trường và tiện ích mở ngay trên Zalo của Phụ huynh.
            </p>
          </div>

          {/* Two Main Product Garden Pavilions */}
          <div className="mt-10 grid gap-8 lg:grid-cols-2 items-stretch">
            {/* Pavilion 01: Website Quản Lý Trường Mầm Non */}
            <article className="pk-sticker-card flex flex-col justify-between bg-gradient-to-b from-[#f2fbff] via-[#fffdf8] to-[#fff8e5] p-6 sm:p-8">
              <div className="space-y-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className="inline-block rounded-full bg-[#cdefff] px-3.5 py-1 text-xs font-extrabold text-[#0b6cb8]">
                      {websiteProd.badge}
                    </span>
                    <h3 className="pk-display pk-h3-card mt-2 font-extrabold text-[#183b56]">
                      {websiteProd.title}
                    </h3>
                    <p className="text-xs sm:text-sm font-bold text-[#0b6cb8]">
                      {websiteProd.subtitle}
                    </p>
                  </div>
                  <AnimatedMascot id="bear" size={76} className="shrink-0" />
                </div>

                <StorybookLaptopMockup
                  src={websiteProd.images[0]}
                  alt={websiteProd.title}
                  caption="Dashboard BMI · Thực đơn · Sổ bé ngoan · Điểm danh"
                />

                <p className="text-sm sm:text-base font-semibold leading-relaxed text-[#2e5370]">
                  {websiteProd.description}
                </p>

                <ul className="space-y-2 text-sm font-bold text-[#183b56]">
                  {websiteProd.highlights.map((hl) => (
                    <li key={hl} className="flex items-start gap-2.5">
                      <span className="mt-0.5 inline-grid h-5 w-5 shrink-0 place-items-center rounded-full bg-[#40b96c] text-xs text-white">
                        ✓
                      </span>
                      <span>{hl}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-7 flex flex-wrap items-center justify-between gap-3 border-t-2 border-dashed border-[#cbe6f7] pt-5">
                <PlayfulButton
                  href={websiteProd.href}
                  variant="candy-ocean"
                  icon="paw"
                >
                  Xem chi tiết Website
                </PlayfulButton>
                <a
                  href="/huong-dan-su-dung#guide-website"
                  className="text-xs sm:text-sm font-extrabold text-[#0b6cb8] hover:underline"
                >
                  📖 Xem HDSD cấp Mầm non →
                </a>
              </div>
            </article>

            {/* Pavilion 02: TITKUL Zalo MiniApp Mầm Non */}
            <article className="pk-sticker-card flex flex-col justify-between bg-gradient-to-b from-[#fff7e5] via-[#fffdf8] to-[#fff4e8] p-6 sm:p-8">
              <div className="space-y-5">
                <div className="flex items-start justify-between gap-3">
                  <div>
                    <span className="inline-block rounded-full bg-[#ffe3a8] px-3.5 py-1 text-xs font-extrabold text-[#8f4900]">
                      {miniappProd.badge}
                    </span>
                    <h3 className="pk-display pk-h3-card mt-2 font-extrabold text-[#183b56]">
                      {miniappProd.title}
                    </h3>
                    <p className="text-xs sm:text-sm font-bold text-[#b85200]">
                      {miniappProd.subtitle}
                    </p>
                  </div>
                  <AnimatedMascot id="rabbit" size={80} className="shrink-0" />
                </div>

                {/* Dual Real MiniApp Screens + Floating Toy Feature Bubbles */}
                <div className="relative flex flex-wrap items-center justify-center gap-4 rounded-3xl border-2 border-dashed border-[#f3cb87] bg-[#fffaf0] py-5 px-3">
                  <StorybookPhoneMockup
                    src={miniappProd.images[0]}
                    alt="Màn hình trang chủ TITKUL Zalo MiniApp Mầm non"
                    badge="Mở trên Zalo"
                    className="-rotate-2"
                  />
                  <StorybookPhoneMockup
                    src={miniappProd.images[1]}
                    alt="Màn hình tiện ích Sổ bé ngoan & Thực đơn trên MiniApp"
                    badge="Zero Install"
                    className="hidden sm:inline-block rotate-2"
                  />
                </div>

                <p className="text-sm sm:text-base font-semibold leading-relaxed text-[#2e5370]">
                  {miniappProd.description}
                </p>

                <ul className="space-y-2 text-sm font-bold text-[#183b56]">
                  {miniappProd.highlights.map((hl) => (
                    <li key={hl} className="flex items-start gap-2.5">
                      <span className="mt-0.5 inline-grid h-5 w-5 shrink-0 place-items-center rounded-full bg-[#ff9b35] text-xs text-white">
                        ★
                      </span>
                      <span>{hl}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="mt-7 flex flex-wrap items-center justify-between gap-3 border-t-2 border-dashed border-[#f1d49f] pt-5">
                <PlayfulButton
                  href={miniappProd.href}
                  variant="candy-mango"
                  icon="paw"
                >
                  Xem chi tiết MiniApp
                </PlayfulButton>
                <a
                  href="/huong-dan-su-dung#guide-miniapp"
                  className="text-xs sm:text-sm font-extrabold text-[#9c4200] hover:underline"
                >
                  📖 HDSD Giáo viên &amp; Phụ huynh →
                </a>
              </div>
            </article>
          </div>

          {/* Companion Mobile App Card: H2School Mầm non + View All Products */}
          <div className="mt-8 pk-cloud-card p-5 sm:p-7 flex flex-col lg:flex-row items-center justify-between gap-6">
            <div className="flex flex-col sm:flex-row items-center gap-5 text-center sm:text-left">
              <img
                src={h2Prod.images[0]}
                alt={h2Prod.title}
                className="h-24 w-auto rounded-2xl border-2 border-[#8bd450] bg-white p-1 shadow-sm object-contain"
                loading="lazy"
              />
              <div>
                <span className="inline-block rounded-full bg-[#dcf8c6] px-3 py-0.5 text-xs font-extrabold text-[#1e7a3b]">
                  {h2Prod.badge}
                </span>
                <h3 className="pk-display mt-1 text-xl sm:text-2xl font-extrabold text-[#183b56]">
                  {h2Prod.title} — Theo dõi tăng trưởng &amp; sinh hoạt của bé
                </h3>
                <p className="mt-1 text-sm font-semibold text-[#2e5370] max-w-2xl">
                  {h2Prod.description}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap items-center justify-center gap-3 shrink-0">
              <PlayfulButton href={h2Prod.href} variant="candy-green" size="sm" icon="paw">
                Xem H2School
              </PlayfulButton>
              <PlayfulButton href="/san-pham" variant="wood" size="sm" icon="bird-sign">
                Tất cả sản phẩm
              </PlayfulButton>
            </div>
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="meadow-hills" />

      {/* =====================================================================
       * SECTION 4 — LỢI ÍCH: SÂN CHƠI "CÙNG NHAU LỚN KHÔN" (BG 04)
       * =================================================================== */}
      <SceneSection
        id="loi-ich-mam-non"
        bgKey="bg04_ground_benefits"
        ariaLabel="Lợi ích cho Nhà trường, Giáo viên và Phụ huynh"
        className="pt-16 pb-48 sm:pt-24 sm:pb-56"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="flex flex-col md:flex-row items-center justify-center gap-4 text-center md:text-left">
            <AnimatedMascot id="giraffe" size={108} label="Hươu cao cổ giới thiệu lợi ích" />
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full border-2 border-white bg-[#fff8e5] px-3.5 py-1 text-xs font-extrabold text-[#8f4900] shadow-xs">
                🎠 Sân chơi kết nối 3 phía · Cùng nhau lớn khôn
              </span>
              <h2 className="pk-sticker-title pk-h2-sec mt-2">
                Niềm vui cho <span className="text-[#1267cc]">Nhà trường</span>,{" "}
                <span className="text-[#e06d06]">Cô giáo</span> &amp;{" "}
                <span className="text-[#1e8744]">Gia đình</span>
              </h2>
            </div>
            <AnimatedMascot id="bee" size={64} className="hidden md:inline-flex" />
          </div>

          <div className="mt-10 grid gap-7 lg:grid-cols-3">
            {PRESCHOOL_STAKEHOLDER_BENEFITS.map((item) => (
              <article
                key={item.key}
                className="pk-sticker-card flex flex-col justify-between p-6 sm:p-7"
                style={{ backgroundColor: "#FFFDF8", borderColor: "#FFFFFF" }}
              >
                <div className="space-y-4">
                  <div
                    className="flex items-center justify-between gap-3 rounded-2xl border-2 p-3.5"
                    style={{
                      backgroundColor: item.bgSoft,
                      borderColor: item.borderHex,
                    }}
                  >
                    <div>
                      <span
                        className="block text-xs font-extrabold uppercase tracking-wide"
                        style={{ color: item.colorHex }}
                      >
                        Dành cho
                      </span>
                      <h3 className="pk-display text-xl font-extrabold text-[#183b56]">
                        {item.audience}
                      </h3>
                    </div>
                    <AnimatedMascot id={item.mascot} size={66} />
                  </div>

                  <h4 className="pk-display text-lg sm:text-xl font-extrabold text-[#183b56]">
                    {item.title}
                  </h4>

                  <ul className="space-y-2.5 text-sm font-semibold leading-relaxed text-[#2e5370]">
                    {item.points.map((pt) => (
                      <li key={pt} className="flex items-start gap-2.5">
                        <span
                          className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full"
                          style={{ backgroundColor: item.colorHex }}
                          aria-hidden="true"
                        />
                        <span>{pt}</span>
                      </li>
                    ))}
                  </ul>
                </div>

                <div className="mt-6 pt-4 border-t-2 border-dashed border-[#e8dfc8]">
                  <PlayfulButton
                    href={item.productHref}
                    variant="sticker"
                    size="sm"
                    icon="wood-explore"
                    className="w-full"
                  >
                    {item.productLabel}
                  </PlayfulButton>
                </div>
              </article>
            ))}
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="meadow-to-forest" />

      {/* =====================================================================
       * SECTION 5 — CÂU CHUYỆN: KHU RỪNG KỂ CHUYỆN (BG 05)
       * =================================================================== */}
      <SceneSection
        id="khu-rung-ke-chuyen"
        bgKey="bg05_ground_stories"
        ariaLabel="Khu rừng kể chuyện: Hoạt động thực tế cùng nhà trường"
        className="pt-16 pb-48 sm:pt-24 sm:pb-56"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="flex flex-col md:flex-row items-center justify-between gap-5">
            <div className="flex flex-col sm:flex-row items-center gap-4 text-center sm:text-left">
              <AnimatedMascot id="squirrel" size={102} label="Sóc nhỏ cầm sách kể chuyện" />
              <div className="rounded-3xl border-[3px] border-white bg-[#fff8e5]/95 px-5 py-4 shadow-lg">
                <span className="text-xs font-extrabold uppercase tracking-wider text-[#9c4200]">
                  📖 Khu rừng kể chuyện · Hoạt động đồng hành thật
                </span>
                <h2 className="pk-display pk-h2-sec font-extrabold text-[#183b56]">
                  Những bước chân TITKUL tại sân trường
                </h2>
              </div>
            </div>
            <PlayfulButton href="/case-study" variant="wood" icon="bird-sign">
              Xem tất cả câu chuyện
            </PlayfulButton>
          </div>

          {cases.length > 0 ? (
            <div className="mt-9 grid gap-7 lg:grid-cols-3">
              {cases.slice(0, 3).map((c) => {
                const story = {
                  tag: "Case Study Mầm non",
                  date: formatViDate(c.created_at) || "TITKUL Mầm non",
                  title: c.title,
                  summary:
                    cleanProductText(c.summary) ||
                    "Câu chuyện đồng hành chuyển đổi số thực tế cùng trường mầm non.",
                  image: resolveNewsImage(c.photo),
                  href: `/${c.slug_vi}`,
                };
                return (
                  <article
                    key={c.id}
                    className="pk-storybook-card flex flex-col justify-between p-5 sm:p-6"
                  >
                    <div className="space-y-3.5">
                      <div className="relative h-48 overflow-hidden rounded-2xl border-2 border-[#f2d6a2] bg-[#fff5de]">
                        <SafeImage
                          src={story.image}
                          fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                          alt={story.title}
                          className="h-full w-full object-cover transition-transform duration-500 hover:scale-105"
                          loading="lazy"
                        />
                        <span className="absolute left-3 top-3 rounded-full border border-white bg-[#ff9b35] px-3 py-0.5 text-[11px] font-extrabold text-white shadow-xs">
                          {story.tag}
                        </span>
                      </div>
                      <span className="block text-xs font-extrabold text-[#8c5319]">
                        🗓️ {story.date}
                      </span>
                      <h3 className="pk-display text-xl font-extrabold leading-snug text-[#183b56]">
                        <a href={story.href} className="hover:text-[#0b6cb8]">
                          {story.title}
                        </a>
                      </h3>
                      <p className="text-sm font-semibold leading-relaxed text-[#2e5370]">
                        {story.summary}
                      </p>
                    </div>

                    <div className="mt-5 pt-3 border-t border-dashed border-[#e2c694]">
                      <PlayfulButton
                        href={story.href}
                        variant="candy-green"
                        size="sm"
                        icon="book"
                      >
                        Đọc câu chuyện
                      </PlayfulButton>
                    </div>
                  </article>
                );
              })}
            </div>
          ) : (
            <div className="mt-9 pk-storybook-card mx-auto max-w-2xl p-6 sm:p-8 text-center space-y-3">
              <h3 className="pk-display text-xl sm:text-2xl font-extrabold text-[#183b56]">
                Chưa có Case Study Mầm non nào được đăng
              </h3>
              <p className="text-sm font-semibold leading-relaxed text-[#2e5370]">
                Khi quản trị viên đăng bài mới tại mục <strong>Case Study Mầm non</strong> trên Sota, các câu chuyện triển khai riêng của bậc Mầm non sẽ tự động xuất hiện tại đây.
              </p>
            </div>
          )}
        </div>
      </SceneSection>

      {/* SIGNATURE CROSS-SECTION TRANSITION: Forest Floor & Ancient Roots → Crystal Underground! */}
      <SceneTransition variant="forest-to-underground" />

      {/* =====================================================================
       * TẦNG 3: LÒNG ĐẤT PHA LÊ KỲ THÚ (MAGICAL UNDERGROUND — BG 06 & BG 07)
       * SECTION 6 (TIN TỨC) · SECTION 7 (VIDEO) · SECTION 8 (HDSD CÚ MÈO)
       * =================================================================== */}
      <SceneSection
        id="tang-long-dat"
        bgKey="bg06_underground_discovery"
        ariaLabel="Tầng Lòng đất kỳ thú: Đường hầm Chuột Chũi, Bảng tin, Rạp chiếu phim và Cú Mèo"
        className="pt-32 pb-36 sm:pt-36 sm:pb-44"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-28">
          {/* Mascots at the entrance to the underground scene. */}
          <div className="flex items-center justify-between px-2 sm:px-8">
            <AnimatedMascot id="worm" size={76} label="Giun đất đội lá chào mừng" />
            <AnimatedMascot id="ant" size={76} label="Kiến nhỏ chăm chỉ" />
          </div>

          {/* SECTION 6 — TIN TỨC: BẢNG TIN VUI NHỘN */}
          <div id="bang-tin-mam-non" className="!mt-8 space-y-7 scroll-mt-24">
            <div className="flex flex-col md:flex-row items-center justify-between gap-4">
              <div className="rounded-3xl border-[3px] border-[#ffe49c] bg-[#fff8e5]/95 px-6 py-4 shadow-md">
                <span className="text-xs font-extrabold uppercase tracking-wider text-[#b85200]">
                  📌 Bảng tin trường mầm non
                </span>
                <h2 className="pk-display pk-h2-sec font-extrabold text-[#183b56]">
                  Tin tức &amp; Hoạt động Mầm non
                </h2>
              </div>
              <PlayfulButton href="/tin-tuc" variant="wood" icon="bird-sign">
                Xem thêm bảng tin
              </PlayfulButton>
            </div>

            {/* Cork & Wooden Bulletin Board */}
            <div className="pk-wood-frame">
              <div className="rounded-[24px] bg-[#f4d39b]/85 p-5 sm:p-7">
                {displayNews.length === 0 && (
                  <p className="pk-pinned-note p-5 text-center font-semibold text-[#183b56]">
                    Chưa có tin tức mầm non được đăng.
                  </p>
                )}
                <div className="grid gap-7 md:grid-cols-3">
                  {displayNews.map((item, idx) => {
                    const href = item.slug_vi.startsWith("san-pham") || item.slug_vi === "case-study"
                      ? `/${item.slug_vi}`
                      : `/${item.slug_vi}`;
                    const tapeColors = [
                      "from-[#ff81b5] to-[#ffa8cc]",
                      "from-[#65d5ff] to-[#9be4ff]",
                      "from-[#8bd450] to-[#b2ea80]",
                    ];
                    const slightTilt = idx === 0 ? "-rotate-1" : idx === 1 ? "rotate-1" : "-rotate-0.5";
                    return (
                      <article
                        key={item.id}
                        className={`pk-pinned-note flex flex-col justify-between p-5 ${slightTilt}`}
                      >
                        <span
                          aria-hidden="true"
                          className={`pk-washi-tape bg-gradient-to-r ${tapeColors[idx % tapeColors.length]}`}
                        />
                        <div className="space-y-3 pt-2">
                          <div className="relative h-44 overflow-hidden rounded-2xl border-2 border-[#ebd09e] bg-white">
                            <SafeImage
                              src={resolveNewsImage(item.photo)}
                              fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                              alt={item.title}
                              className="h-full w-full object-cover"
                              loading="lazy"
                            />
                            <span className="absolute right-2.5 top-2.5 rounded-full border border-white bg-[#40b96c] px-2.5 py-0.5 text-[11px] font-extrabold text-white shadow-xs">
                              Tin mới
                            </span>
                          </div>

                          <div className="flex items-center justify-between text-xs font-extrabold text-[#8c5319]">
                            <span>{formatViDate(item.created_at) || "Chuyên mục Mầm non"}</span>
                            <span aria-hidden="true">⭐</span>
                          </div>

                          <h3 className="pk-display text-lg sm:text-xl font-extrabold leading-snug text-[#183b56]">
                            <a href={href} className="hover:text-[#0b6cb8]">
                              {item.title}
                            </a>
                          </h3>

                          {item.summary && (
                            <p className="text-sm font-semibold leading-relaxed text-[#2e5370] line-clamp-3">
                              {cleanProductText(item.summary)}
                            </p>
                          )}
                        </div>

                        <div className="mt-4 pt-3 border-t border-dashed border-[#e5cca0]">
                          <a
                            href={href}
                            className="inline-flex items-center gap-1.5 text-sm font-extrabold text-[#0b6cb8] hover:text-[#d92d20]"
                          >
                            <span>Đọc tờ tin này</span>
                            <span aria-hidden="true">→</span>
                          </a>
                        </div>
                      </article>
                    );
                  })}
                </div>
              </div>
            </div>
          </div>

          {/* SECTION 7 — VIDEO: RẠP CHIẾU PHIM TÍ HON */}
          {videos.length > 0 && (
            <div id="rap-chieu-phim-ti-hon" className="space-y-6 scroll-mt-24">
              <div className="rounded-3xl border-[3px] border-[#ffe49c] bg-[#fff8e5]/95 px-6 py-4 shadow-md inline-block">
                <span className="text-xs font-extrabold uppercase tracking-wider text-[#d93b3b]">
                  🎬 Rạp chiếu phim tí hon dưới hang pha lê
                </span>
                <h2 className="pk-display pk-h2-sec font-extrabold text-[#183b56]">
                  Xem video giải pháp &amp; hướng dẫn thực tế
                </h2>
              </div>
              <PreschoolVideoCinemaSection videos={videos} showViewAllButton />
            </div>
          )}

          {/* SECTION 8 — HDSD: GÓC HỌC TẬP CỦA CÚ MÈO */}
          {guides.length > 0 && (
            <div id="goc-hoc-tap-cu-meo" className="scroll-mt-24">
              <PreschoolOwlGuideSection resources={guides} showFullLibraryLink />
            </div>
          )}
        </div>
      </SceneSection>

      <SceneTransition variant="underground-to-village" />

      {/* =====================================================================
       * SECTION 9 & 11 — LIÊN HỆ HÒM THƯ & FOOTER NGÔI LÀNG LÒNG ĐẤT (BG 07)
       * =================================================================== */}
      <SceneSection
        id="lien-he-titkul"
        bgKey="bg07_underground_footer"
        ariaLabel="Hòm thư liên hệ và Ngôi làng tạm biệt TITKUL Mầm non"
        className="pt-32 sm:pt-36 pb-32"
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <PreschoolContactMailboxForm />
        </div>

        <PreschoolFooter embeddedInContactScene />
      </SceneSection>
    </div>
    </ScrollDepthStage>
  );
}

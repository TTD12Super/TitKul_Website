"use client";

import React, { useEffect, useState } from "react";
import { PUBLIC_NEWS_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicArticle } from "@/lib/publicApi";
import { cleanProductText } from "@/lib/productCatalog";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

type PreschoolOfflineStory = {
  category: string;
  date: string;
  title: string;
  paragraphs: string[];
  image: string;
  alt: string;
  caption: string;
  quote?: string;
  tags?: string[];
  highlights?: Array<[string, string]>;
};

/**
 * 4 câu chuyện thực tế dành riêng cho bậc Mầm non — trích xuất từ các hoạt động,
 * buổi tập huấn trường mầm non, hội nghị Giáo dục Mầm non và chuyên đề dinh dưỡng trẻ của TITKUL.
 * Bố cục cuộn dọc xen kẽ trái/phải đồng bộ cấu trúc với trang Case Study Web chính nhưng mang trọn ngôn ngữ mỹ thuật Mầm non.
 */
const PRESCHOOL_STORIES: PreschoolOfflineStory[] = [
  {
    category: "Tập huấn tại trường",
    date: "Đào tạo trực tiếp Web & Zalo Mini App",
    title: "Cầm tay chỉ việc cùng các cô giáo mầm non ngay tại lớp học",
    paragraphs: [
      "Trong các buổi tập huấn trực tiếp tại trường mầm non, đội ngũ kỹ thuật và triển khai TITKUL đến tận phòng họp và lớp học để hướng dẫn giáo viên làm quen, thao tác thử nghiệm từng nghiệp vụ chăm sóc và kết nối Nhà trường – Cô giáo – Phụ huynh.",
      "Từ Điểm danh thông minh buổi sáng, Sổ Bé Ngoan điện tử, Nhắc thuốc, Cân AI – BMI đến Quản lý bán trú và Truy xuất nguồn gốc thực phẩm, các cô đều được thực hành trực tiếp trên cả nền tảng Web và Zalo Mini App di động để tự tin áp dụng hằng ngày.",
    ],
    image:
      "/upload/news/178849206823720662728242083551313762556599233633440dc782cf5b4e3579714e4ea422e155536-1602.jpg",
    alt: "Tập huấn trực tiếp giáo viên mầm non sử dụng hệ thống TITKUL",
    caption:
      "Đội ngũ TITKUL trực tiếp hướng dẫn các cô giáo mầm non thực hành hệ thống Web & Zalo Mini App tại trường",
    tags: ["Điểm danh thông minh", "Sổ Bé Ngoan", "Zalo Mini App", "Nhắc thuốc & Bán trú"],
    highlights: [
      ["Hoạt động chính", "Hướng dẫn trực tiếp giáo viên thao tác trên Web & Zalo Mini App"],
      ["Giá trị thực tế", "Giảm sổ sách thủ công, kết nối phụ huynh nhanh gọn trong giờ đón – trả trẻ"],
    ],
  },
  {
    category: "Bồi dưỡng chuyên môn",
    date: "16/07/2026 · Sở GD&ĐT TP.HCM",
    title: "Đồng hành chuyên đề nuôi dưỡng, chăm sóc trẻ tại cơ sở mầm non độc lập",
    paragraphs: [
      "Ngày 16/07/2026, Công ty Cổ phần TITKUL tham gia buổi bồi dưỡng chuyên môn chuyên đề “Công tác nuôi dưỡng, chăm sóc cho trẻ tại cơ sở giáo dục mầm non độc lập” do Sở Giáo dục và Đào tạo TP. Hồ Chí Minh tổ chức.",
      "Tại chương trình, đại diện TITKUL đã trao đổi cùng quý Thầy Cô và cán bộ quản lý về những giải pháp số hóa khẩu phần dinh dưỡng, theo dõi sức khỏe và nâng cao chất lượng chăm sóc trẻ sát với điều kiện vận hành thực tế của từng cơ sở mầm non.",
    ],
    image: "/upload/news/694b5570-a53e-49bb-aa0f-27d71414f7ed-9583.png",
    alt: "Buổi bồi dưỡng chuyên môn nuôi dưỡng, chăm sóc trẻ mầm non độc lập",
    caption:
      "TITKUL chia sẻ giải pháp công nghệ chăm sóc trẻ tại buổi bồi dưỡng chuyên môn Giáo dục Mầm non TP.HCM (16/07/2026)",
    quote:
      "Chuyển đổi số mầm non không chỉ là đưa công nghệ vào nhà trường, mà phải xuất phát từ nhu cầu thực tế, hỗ trợ đúng người, đúng việc cho cô giáo, nhà trường và trẻ em.",
  },
  {
    category: "Hội nghị Giáo dục Mầm non",
    date: "05/08/2026 · Định hướng năm học mới",
    title: "Hệ sinh thái chuyển đổi số lấy trẻ làm trung tâm tại Hội nghị Giáo dục Mầm non",
    paragraphs: [
      "Đồng hành cùng Hội thảo đánh giá công tác chuyển đổi số cấp học Giáo dục Mầm non và Hội nghị Tổng kết, triển khai nhiệm vụ Giáo dục Mầm non năm học 2026 – 2027 tại TP.HCM, TITKUL giới thiệu bức tranh hệ sinh thái trường mầm non số toàn diện.",
      "Tại khu vực trải nghiệm, Ban Giám hiệu và các đại biểu trực tiếp tham quan các phân hệ chuyên biệt cho bậc Mầm non: Quản lý trường học H2School, Sổ Bé Ngoan điện tử, Học phí không tiền mặt, Tick Xanh an toàn thực phẩm số và Hồ sơ sức khỏe học đường.",
    ],
    image: "/upload/news/96ptb2-246-8792.jpg",
    alt: "TITKUL tại Hội nghị Tổng kết và triển khai nhiệm vụ Giáo dục Mầm non",
    caption:
      "Đại biểu và Ban Giám hiệu các trường tham quan giải pháp tại Hội nghị Giáo dục Mầm non TP.HCM (05/08/2026)",
    tags: ["Lấy trẻ làm trung tâm", "Tick Xanh thực phẩm", "Hồ sơ sức khỏe trẻ"],
  },
  {
    category: "Dinh dưỡng & Vận hành số",
    date: "Phối hợp chuyên môn HCDC TP.HCM & H2School",
    title: "Ứng dụng AI Dinh dưỡng & số hóa nhịp quản lý trường mầm non hằng ngày",
    paragraphs: [
      "Từ buổi làm việc chuyên môn cùng Trung tâm Kiểm soát bệnh tật TP.HCM (HCDC) đến quá trình triển khai phần mềm H2School tại các trường mầm non, TITKUL phát triển phân hệ “AI Dinh dưỡng” hỗ trợ đánh giá chỉ số BMI, chiều cao, cân nặng và gợi ý thực đơn phù hợp cho từng bé.",
      "Mọi hoạt động hằng ngày từ đón trẻ, theo dõi bữa ăn bán trú, giấc ngủ đến thông báo học phí đều được quy tụ trên một nền tảng thân thiện, giúp Ban Giám hiệu nắm bắt tức thời và phụ huynh an tâm đồng hành cùng con mỗi ngày.",
    ],
    image: "/upload/news/titkul-ai-dinh-duong-mam-non-1-8199.jpg",
    alt: "Làm việc chuyên môn cùng HCDC TP.HCM về AI Dinh dưỡng mầm non",
    caption:
      "Buổi làm việc chuyên môn giữa TITKUL và Trung tâm Kiểm soát bệnh tật TP.HCM (HCDC) về AI Dinh dưỡng chăm sóc sức khỏe trẻ mầm non",
    quote:
      "Mỗi tính năng nhỏ từ bữa ăn, cân đo BMI đến Sổ Bé Ngoan đều là một mảnh ghép thiết thực tạo nên ngôi trường mầm non số ấm áp và minh bạch.",
  },
];

const PRESCHOOL_GALLERY = [
  [
    "/upload/news/17894835644358904065970932823302g70630589876995503542250422ec13dd89c4718c9134f6c295b-3250.jpg",
    "Tập huấn quản lý trường mầm non",
    "Làm việc & tập huấn tại trường mầm non",
    "Đội ngũ TITKUL hướng dẫn vận hành phần mềm quản lý trường mầm non trực tiếp tại đơn vị",
  ],
  [
    "/upload/news/1788492068186206627282420835513137625565992336334402e130eeb141a9b054fcdbfbc14bb47ee-9816.jpg",
    "Giáo viên mầm non thực hành",
    "Cô giáo thực hành Sổ Bé Ngoan & Mini App",
    "Các cô giáo mầm non trực tiếp thao tác cập nhật thông tin trẻ trên hệ thống số",
  ],
  [
    "/upload/news/0eff6a08-8040-465e-bbea-5b9af9f071ba-5840.png",
    "Chuyên đề nuôi dưỡng chăm sóc trẻ",
    "Bồi dưỡng chuyên môn Mầm non · 16/07/2026",
    "Chuyên đề công tác nuôi dưỡng, chăm sóc trẻ tại cơ sở giáo dục mầm non độc lập TP.HCM",
  ],
  [
    "/upload/news/96ptb2-286-4194.jpg",
    "Hội nghị Giáo dục Mầm non",
    "Hội nghị Giáo dục Mầm non · 05/08/2026",
    "Gian trưng bày và giới thiệu hệ sinh thái chuyển đổi số Giáo dục Mầm non TITKUL",
  ],
  [
    "/upload/news/ce306c0c7e50970ece41-4926.jpg",
    "Hội thảo chuyển đổi số Mầm non",
    "Hội thảo Chuyển đổi số Mầm non TP.HCM",
    "TITKUL tham dự Hội thảo đánh giá công tác chuyển đổi số cấp học Giáo dục Mầm non",
  ],
  [
    "/upload/news/17897916048762280085745704985651g70630589876995503546ad8f36c65430041386f6c5642abc5b1-5720.jpg",
    "Đồng hành cùng nhà trường mầm non",
    "Số hóa nghiệp vụ chăm sóc trẻ hằng ngày",
    "Buổi tập huấn ứng dụng Điểm danh thông minh, Cân AI – BMI và Quản lý bán trú tại trường",
  ],
] as const;

const PRESCHOOL_PILLARS = [
  [
    "01 · Trực tiếp tại lớp",
    "Tập huấn cùng cô giáo",
    "Cầm tay chỉ việc trên Web & Zalo Mini App sát với nhịp đón – trả trẻ thực tế.",
  ],
  [
    "02 · Nuôi dưỡng & Bán trú",
    "AI Dinh dưỡng & Tick Xanh",
    "Theo dõi BMI, khẩu phần ăn, nhắc thuốc và truy xuất nguồn gốc thực phẩm minh bạch.",
  ],
  [
    "03 · Đồng hành chuyên môn",
    "Gắn kết cùng ngành Mầm non",
    "Tham gia các hội thảo, chuyên đề chăm sóc trẻ mầm non tại TP.HCM và các địa phương.",
  ],
  [
    "04 · Cầu nối yêu thương",
    "Sổ Bé Ngoan trên Zalo",
    "Giúp phụ huynh theo dõi nhật ký ăn – ngủ – học tập của bé mọi lúc một cách an tâm.",
  ],
] as const;

const PRESCHOOL_STEPS = [
  [
    "Khảo sát nhịp vận hành lớp",
    "Đến trực tiếp trường mầm non lắng nghe quy trình đón trẻ, điểm danh, ăn bán trú và thu học phí hiện tại.",
  ],
  [
    "Thiết lập theo từng độ tuổi",
    "Cấu hình danh sách nhóm lớp Nhà trẻ – Mẫu giáo, thực đơn dinh dưỡng và biểu mẫu Sổ Bé Ngoan phù hợp.",
  ],
  [
    "Cầm tay chỉ việc cùng các cô",
    "Tập huấn trực tiếp cho Ban Giám hiệu, giáo viên đứng lớp và bộ phận cấp dưỡng thao tác thuần thục.",
  ],
  [
    "Đồng hành suốt năm học",
    "Hỗ trợ nhanh chóng trong suốt quá trình vận hành và tiếp thu phản hồi từ các cô cùng phụ huynh.",
  ],
] as const;

function resolveImage(photo?: string): string {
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

/**
 * TITKUL Mầm non — Dedicated Case Study Page (`/case-study`)
 * 1) Hiển thị đầy đủ 4 câu chuyện thực tế của bậc Mầm non theo bố cục cuộn dọc xen kẽ như Web chính,
 *    kèm quy trình đồng hành 4 bước và thư viện ảnh thực tế mầm non có phóng to (lightbox).
 * 2) Kết nối độc lập với API `Case Study Mầm non` trên Sota (`/api/public/mamnon/case-studies`).
 */
export function CaseStudyPage({ cases }: { cases: PublicArticle[] }) {
  const [lightbox, setLightbox] = useState<number | null>(null);
  const allPhotos = [
    ...PRESCHOOL_STORIES.map((s) => ({ image: s.image, caption: s.caption })),
    ...PRESCHOOL_GALLERY.map(([image, , , caption]) => ({ image, caption })),
  ];

  useEffect(() => {
    if (lightbox === null) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setLightbox(null);
      if (event.key === "ArrowRight")
        setLightbox((cur) => (cur === null ? null : (cur + 1) % allPhotos.length));
      if (event.key === "ArrowLeft")
        setLightbox((cur) =>
          cur === null ? null : (cur - 1 + allPhotos.length) % allPhotos.length
        );
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [lightbox, allPhotos.length]);

  return (
    <div className="pk-world min-h-screen">
      {/* 1. Forest Hero — Cổng vào Khu rừng Kể chuyện Mầm non */}
      <SceneSection bgKey="bg05_ground_stories" className="pb-16">
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-8 space-y-8">
          <div className="grid gap-8 lg:grid-cols-12 items-center">
            <div className="lg:col-span-7 pk-cloud-card p-6 sm:p-9 space-y-4">
              <div className="flex flex-wrap items-center gap-3">
                <AnimatedMascot id="squirrel" size={76} label="Sóc nhỏ cầm sách kể chuyện mầm non" />
                <span className="inline-block rounded-full bg-[#ffe89e] px-4 py-1.5 text-xs font-extrabold text-[#7d491b]">
                  📖 Thực tế đồng hành · Chuyên biệt bậc Mầm non
                </span>
              </div>
              <h1 className="pk-sticker-title pk-h1-hero">
                Hành trình TITKUL <span className="text-[#1e8744]">bước vào sân trường</span> cùng cô &amp; trẻ mầm non
              </h1>
              <p className="pk-body-lead font-semibold text-[#2e5370]">
                Ghi lại những buổi tập huấn trực tiếp cùng các cô giáo, chuyên đề nuôi dưỡng – chăm sóc trẻ và các hội nghị Giáo dục Mầm non mà đội ngũ TITKUL vinh dự đồng hành.
              </p>
              <div className="flex flex-wrap gap-3 pt-1">
                <PlayfulButton href="#cs-offline-stories" variant="candy-mango" icon="book">
                  Xem hoạt động thực tế ↓
                </PlayfulButton>
                <PlayfulButton href="#cs-gallery" variant="wood" icon="wood-explore">
                  Thư viện ảnh mầm non
                </PlayfulButton>
              </div>
            </div>

            <div className="lg:col-span-5">
              <button
                type="button"
                onClick={() => setLightbox(0)}
                aria-label="Phóng to ảnh tập huấn giáo viên mầm non"
                className="pk-storybook-card w-full cursor-zoom-in p-3.5 text-left transition-transform duration-300 hover:-translate-y-1"
              >
                <div className="overflow-hidden rounded-2xl border-2 border-[#ebd09c] bg-[#fff5de]">
                  <SafeImage
                    src={PRESCHOOL_STORIES[0].image}
                    fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                    alt={PRESCHOOL_STORIES[0].alt}
                    className="h-[270px] sm:h-[300px] w-full object-cover"
                  />
                </div>
                <div className="mt-3 flex items-center justify-between gap-2 px-2 text-xs font-extrabold">
                  <span className="text-[#183b56]">Tập huấn trực tiếp giáo viên Mầm non</span>
                  <span className="rounded-full bg-[#ffe89e] px-3 py-0.5 text-[#8c4a08]">TP.HCM</span>
                </div>
              </button>
            </div>
          </div>

          {/* 4 trụ cột đồng hành Mầm non */}
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {PRESCHOOL_PILLARS.map(([eyebrow, title, desc], idx) => (
              <article
                key={title}
                className="pk-sticker-card p-5"
                style={{ backgroundColor: "#FFFDF7", borderColor: "#FFFFFF" }}
              >
                <span
                  className={`text-xs font-extrabold uppercase tracking-wider ${
                    idx % 2 === 0 ? "text-[#0b6cb8]" : "text-[#d95b00]"
                  }`}
                >
                  {eyebrow}
                </span>
                <h2 className="pk-display mt-1.5 text-lg font-extrabold text-[#183b56]">{title}</h2>
                <p className="mt-1 text-xs font-semibold leading-relaxed text-[#2e5370]">{desc}</p>
              </article>
            ))}
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="meadow-hills" />

      {/* 2. 4 câu chuyện thực tế Mầm non cuộn dọc xen kẽ (tương tự bố cục Web chính) */}
      <SceneSection bgKey="bg04_ground_benefits" className="py-16 sm:py-24">
        <main data-view="casestudy" className="mx-auto max-w-7xl px-4 sm:px-6 space-y-20">
          <section id="cs-offline-stories" className="space-y-16 scroll-mt-24">
            <header className="mx-auto max-w-3xl text-center space-y-3">
              <span className="inline-block rounded-full border-2 border-white bg-[#fff8e5] px-4 py-1 text-xs font-extrabold text-[#9c4200] shadow-xs">
                🌱 Nhật ký đồng hành Giáo dục Mầm non
              </span>
              <h2 className="pk-sticker-title pk-h2-sec">
                Những buổi gặp gỡ tại sân trường mầm non
              </h2>
              <p className="pk-cloud-card p-4 sm:p-5 text-sm sm:text-base font-semibold leading-relaxed text-[#2e5370]">
                Mỗi chuyến tập huấn tại lớp học và mỗi hội thảo chuyên môn mầm non đều giúp TITKUL lắng nghe rõ hơn nhịp làm việc của các cô giáo, sự quan tâm của phụ huynh và yêu cầu chăm sóc an toàn cho từng bé.
              </p>
            </header>

            <div className="space-y-14">
              {PRESCHOOL_STORIES.map((story, index) => {
                const reversed = index % 2 === 1;
                return (
                  <article
                    key={story.title}
                    className="pk-storybook-card grid gap-7 lg:grid-cols-12 lg:gap-10 items-center p-5 sm:p-8"
                  >
                    <button
                      type="button"
                      data-lightbox={story.image}
                      data-caption={story.caption}
                      aria-label={`Phóng to ${story.caption}`}
                      onClick={() => setLightbox(index)}
                      className={`lg:col-span-6 group cursor-zoom-in text-left ${
                        reversed ? "lg:order-2" : ""
                      }`}
                    >
                      <div className="overflow-hidden rounded-3xl border-[3px] border-[#ebd09c] bg-[#fff5de] p-2 shadow-md">
                        <SafeImage
                          src={story.image}
                          fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                          alt={story.alt}
                          className="h-[260px] sm:h-[330px] w-full rounded-2xl object-cover transition-transform duration-700 group-hover:scale-105"
                          loading="lazy"
                        />
                      </div>
                      <span className="mt-2.5 block px-2 text-xs font-bold text-[#7d491b]">
                        🔍 {story.caption}
                      </span>
                    </button>

                    <div className={`lg:col-span-6 space-y-4 ${reversed ? "lg:order-1" : ""}`}>
                      <div className="flex flex-wrap items-center gap-2.5">
                        <span
                          className={`rounded-full px-3.5 py-1 text-xs font-extrabold uppercase tracking-wide ${
                            reversed
                              ? "bg-[#ffe3ef] text-[#b82564]"
                              : "bg-[#e3f5ff] text-[#0b6cb8]"
                          }`}
                        >
                          {story.category}
                        </span>
                        <span className="text-xs font-extrabold text-[#8c5319]">
                          🗓️ {story.date}
                        </span>
                      </div>

                      <h3 className="pk-display text-2xl sm:text-3xl font-extrabold leading-tight text-[#183b56]">
                        {story.title}
                      </h3>

                      {story.paragraphs.map((paragraph, pIdx) => (
                        <p
                          key={pIdx}
                          className="text-sm sm:text-base font-semibold leading-relaxed text-[#2e5370]"
                        >
                          {paragraph}
                        </p>
                      ))}

                      {story.quote && (
                        <blockquote className="rounded-2xl border-l-4 border-[#ff9b35] bg-[#fff6df] p-4 text-sm font-bold italic leading-relaxed text-[#5e371e]">
                          “{story.quote}”
                        </blockquote>
                      )}

                      {story.tags && (
                        <div className="flex flex-wrap gap-2 pt-1">
                          {story.tags.map((tag) => (
                            <span
                              key={tag}
                              className="rounded-full border-2 border-[#ebd09c] bg-[#fffdf7] px-3.5 py-1 text-xs font-extrabold text-[#183b56]"
                            >
                              ✨ {tag}
                            </span>
                          ))}
                        </div>
                      )}

                      {story.highlights && (
                        <div className="grid gap-3 sm:grid-cols-2 pt-1">
                          {story.highlights.map(([label, text], hIdx) => (
                            <div
                              key={label}
                              className="rounded-2xl border-2 border-[#ebd09c] bg-[#fff8e5] p-3.5"
                            >
                              <span
                                className={`text-[11px] font-extrabold uppercase tracking-wider ${
                                  hIdx === 0 ? "text-[#0b6cb8]" : "text-[#d95b00]"
                                }`}
                              >
                                {label}
                              </span>
                              <p className="mt-1 text-xs sm:text-sm font-extrabold text-[#183b56]">
                                {text}
                              </p>
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </article>
                );
              })}
            </div>
          </section>

          {/* 3. Quy trình 4 bước đồng hành cùng trường mầm non */}
          <section className="space-y-8">
            <header className="mx-auto max-w-2xl text-center space-y-2">
              <span className="inline-block rounded-full border-2 border-white bg-[#fff8e5] px-4 py-1 text-xs font-extrabold text-[#1e8744]">
                🤝 Quy trình đồng hành thực tế
              </span>
              <h2 className="pk-sticker-title pk-h2-sec">
                Cách TITKUL hợp tác cùng một trường mầm non
              </h2>
            </header>

            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
              {PRESCHOOL_STEPS.map(([title, desc], idx) => (
                <article
                  key={title}
                  className="pk-sticker-card p-6 space-y-3"
                  style={{ backgroundColor: "#FFFDF8", borderColor: "#FFFFFF" }}
                >
                  <span
                    className={`inline-flex h-11 w-11 items-center justify-center rounded-full text-base font-extrabold text-white shadow-sm ${
                      idx % 2 === 0 ? "bg-[#209cee]" : "bg-[#ff9b35]"
                    }`}
                  >
                    {String(idx + 1).padStart(2, "0")}
                  </span>
                  <h3 className="pk-display text-lg font-extrabold text-[#183b56]">{title}</h3>
                  <p className="text-xs sm:text-sm font-semibold leading-relaxed text-[#2e5370]">
                    {desc}
                  </p>
                </article>
              ))}
            </div>
          </section>

          {/* 4. Danh sách Case Study Mầm non đồng bộ trực tiếp từ Sota (`/api/content/case-study-mamnon`) */}
          {cases.length > 0 && (
            <section className="space-y-7 data-content">
              <div className="text-center space-y-2">
                <span className="inline-block rounded-full border-2 border-white bg-[#fff8e5] px-4 py-1 text-xs font-extrabold text-[#0b6cb8]">
                  📚 Hồ sơ câu chuyện triển khai · Quản lý từ Sota
                </span>
                <h2 className="pk-sticker-title pk-h2-sec">
                  Các câu chuyện triển khai trường mầm non ({cases.length})
                </h2>
              </div>

              <div className="grid gap-7 md:grid-cols-2 lg:grid-cols-2">
                {cases.map((item) => {
                  const img = resolveImage(item.photo);
                  const dateLabel = formatViDate(item.created_at);
                  const summary = cleanProductText(item.summary);
                  return (
                    <article
                      key={item.id}
                      className="pk-storybook-card flex flex-col justify-between p-5 sm:p-6"
                    >
                      <div className="space-y-3.5">
                        <a
                          href={`/${item.slug_vi}`}
                          className="relative block h-52 overflow-hidden rounded-2xl border-2 border-[#ebd09c] bg-[#fff5de]"
                        >
                          <SafeImage
                            src={img}
                            fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                            alt={item.title}
                            className="h-full w-full object-cover transition-transform duration-500 hover:scale-105"
                            loading="lazy"
                          />
                          <span className="absolute left-3 top-3 rounded-full border border-white bg-[#ff9b35] px-3 py-0.5 text-[11px] font-extrabold text-white shadow-xs">
                            Case Study Mầm non
                          </span>
                        </a>

                        <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-extrabold text-[#8c5319]">
                          <span>🗓️ {dateLabel || "TITKUL Mầm non"}</span>
                          {item.address && <span>📍 {cleanProductText(item.address)}</span>}
                        </div>

                        <h3 className="pk-display text-xl font-extrabold leading-snug text-[#183b56]">
                          <a href={`/${item.slug_vi}`} className="hover:text-[#0b6cb8]">
                            {item.title}
                          </a>
                        </h3>

                        {summary && (
                          <p className="text-sm font-semibold leading-relaxed text-[#2e5370] line-clamp-3">
                            {summary}
                          </p>
                        )}
                      </div>

                      <div className="mt-5 pt-3 border-t border-dashed border-[#e2c694]">
                        <PlayfulButton
                          href={`/${item.slug_vi}`}
                          variant="candy-green"
                          size="sm"
                          icon="book"
                        >
                          Đọc chi tiết câu chuyện
                        </PlayfulButton>
                      </div>
                    </article>
                  );
                })}
              </div>
            </section>
          )}
        </main>
      </SceneSection>

      <SceneTransition variant="meadow-to-forest" />

      {/* 5. Thư viện hình ảnh thực tế Mầm non & CTA đặt lịch khảo sát */}
      <SceneSection bgKey="bg05_ground_stories" className="pt-16 pb-48 sm:pt-20 sm:pb-56">
        <div className="mx-auto max-w-7xl px-4 sm:px-6 space-y-16">
          <section id="cs-gallery" className="space-y-7 scroll-mt-24">
            <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-4">
              <div className="rounded-3xl border-[3px] border-white bg-[#fff8e5]/95 px-6 py-4 shadow-md">
                <span className="text-xs font-extrabold uppercase tracking-wider text-[#b85200]">
                  📸 Thư viện hình ảnh thực tế
                </span>
                <h2 className="pk-display pk-h2-sec font-extrabold text-[#183b56]">
                  Khoảnh khắc đồng hành cùng Giáo dục Mầm non
                </h2>
              </div>
              <span className="rounded-full border-2 border-white bg-[#fff8e5] px-4 py-1.5 text-xs font-extrabold text-[#7d491b] self-start sm:self-auto">
                🔍 Bấm vào từng ảnh để xem phóng to
              </span>
            </div>

            <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
              {PRESCHOOL_GALLERY.map(([image, alt, title, caption], idx) => (
                <button
                  key={image}
                  type="button"
                  data-lightbox={image}
                  data-caption={caption}
                  aria-label={`Phóng to ${caption}`}
                  onClick={() => setLightbox(PRESCHOOL_STORIES.length + idx)}
                  className="pk-sticker-card group cursor-zoom-in overflow-hidden p-2.5 text-left"
                  style={{ backgroundColor: "#FFFDF7", borderColor: "#FFFFFF" }}
                >
                  <div className="overflow-hidden rounded-2xl border border-[#ebd09c] bg-[#fff5de]">
                    <SafeImage
                      src={image}
                      fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                      alt={alt}
                      className="h-56 w-full object-cover transition-transform duration-700 group-hover:scale-105"
                      loading="lazy"
                    />
                  </div>
                  <span className="block px-2 pt-3 pb-1 text-xs sm:text-sm font-extrabold text-[#183b56]">
                    {title}
                  </span>
                </button>
              ))}
            </div>
          </section>

          {/* CTA Đặt lịch khảo sát tại trường mầm non */}
          <div className="pk-cloud-card mx-auto max-w-4xl p-7 sm:p-10 text-center space-y-4">
            <div className="flex justify-center">
              <AnimatedMascot id="elephant" size={88} label="Voi con mời liên hệ tư vấn" />
            </div>
            <span className="inline-block rounded-full bg-[#ffe89e] px-4 py-1 text-xs font-extrabold text-[#7d491b]">
              🏫 Khảo sát &amp; Demo trực tiếp tại trường
            </span>
            <h2 className="pk-display text-2xl sm:text-3xl font-extrabold text-[#183b56]">
              Mời đội ngũ TITKUL đến trình diễn trực tiếp tại trường mầm non của bạn
            </h2>
            <p className="mx-auto max-w-2xl text-sm sm:text-base font-semibold text-[#2e5370]">
              Chúng tôi sẵn sàng sắp xếp lịch gặp gỡ Ban Giám hiệu, tổ chức buổi demo thực tế và hướng dẫn thử nghiệm cho các cô giáo ngay tại trường.
            </p>
            <div className="flex flex-wrap justify-center gap-3 pt-2">
              <PlayfulButton href="/lien-he" variant="candy-mango" icon="phone">
                Đặt lịch làm việc trực tiếp
              </PlayfulButton>
              <PlayfulButton href="/san-pham" variant="cloud" icon="wood-explore">
                Xem giải pháp Mầm non
              </PlayfulButton>
            </div>
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />
      <PreschoolFooter />

      {/* Lightbox phóng to hình ảnh thực tế */}
      {lightbox !== null && allPhotos[lightbox] && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Ảnh thực tế phóng to"
          onClick={(e) => {
            if (e.target === e.currentTarget) setLightbox(null);
          }}
          className="fixed inset-0 z-[220] flex items-center justify-center bg-[#183b56]/88 backdrop-blur-sm p-4"
        >
          <div className="relative w-full max-w-5xl rounded-[32px] border-4 border-white bg-[#fffdf6] p-4 shadow-2xl">
            <button
              type="button"
              aria-label="Đóng ảnh"
              onClick={() => setLightbox(null)}
              className="absolute -right-3 -top-3 z-10 inline-flex h-11 w-11 items-center justify-center rounded-full border-[3px] border-white bg-[#ff6868] text-lg font-extrabold text-white shadow-[0_4px_0_#a62222] cursor-pointer"
            >
              ✕
            </button>
            <SafeImage
              src={allPhotos[lightbox].image}
              fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
              alt={allPhotos[lightbox].caption}
              className="max-h-[75vh] w-full rounded-2xl bg-[#fff8e5] object-contain"
            />
            <p className="pt-3 text-center pk-display text-sm sm:text-base font-extrabold text-[#183b56]">
              {allPhotos[lightbox].caption}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

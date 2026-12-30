import React from "react";
import { PUBLIC_NEWS_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicArticle } from "@/lib/publicApi";
import { cleanProductText } from "@/lib/productCatalog";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

export const articleCollectionLabels: Record<string, { title: string; badge: string; back: string }> = {
  "tin-tuc": { title: "Bảng tin trường mầm non", badge: "Bảng tin TITKUL Mầm non", back: "/tin-tuc" },
  "case-study": { title: "Khu rừng kể chuyện", badge: "Case Study TITKUL Mầm non", back: "/case-study" },
  "case-study-mamnon": { title: "Khu rừng kể chuyện", badge: "Case Study TITKUL Mầm non", back: "/case-study" },
  "du-an": { title: "Dự án mầm non", badge: "Dự án TITKUL", back: "/du-an" },
  "dich-vu": { title: "Dịch vụ đồng hành", badge: "Dịch vụ TITKUL", back: "/dich-vu" },
  "tinh-nang": { title: "Tính năng nổi bật", badge: "Khám phá tính năng", back: "/tinh-nang-noi-bat" },
  "huong-dan": { title: "Hướng dẫn sử dụng", badge: "Thư viện Cú Mèo", back: "/huong-dan-su-dung" },
};

function formatDate(value?: number | string): string {
  if (!value) return "";
  const date = typeof value === "number" ? new Date(value * 1000) : new Date(value);
  if (Number.isNaN(date.getTime())) return "";
  return new Intl.DateTimeFormat("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
  }).format(date);
}

function imagePath(path?: string): string {
  if (!path) return "/assets/images/titkul/practical/school-training.png";
  if (/^(https?:)?\/\//i.test(path) || path.startsWith("/")) return path;
  return `/upload/news/${path.split("/").map(encodeURIComponent).join("/")}`;
}

export function ArticleListPage({
  type,
  items,
  page = 1,
  total = 0,
}: {
  type: string;
  items: PublicArticle[];
  page?: number;
  total?: number;
}) {
  const labels = articleCollectionLabels[type] ?? articleCollectionLabels["tin-tuc"];
  const totalPages = Math.ceil(total / 6);

  const tapeColors = [
    "from-[#ff81b5] to-[#ffa8cc]",
    "from-[#65d5ff] to-[#9be4ff]",
    "from-[#8bd450] to-[#b2ea80]",
    "from-[#ffd83d] to-[#ffe985]",
  ];

  return (
    <div className="pk-world min-h-screen">
      {/* Header & Bulletin Banner */}
      <SceneSection bgKey="bg01_sky_hero" className="pb-14">
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-8">
          <div className="pk-cloud-card mx-auto max-w-4xl p-6 sm:p-9 text-center space-y-3">
            <div className="flex justify-center gap-3">
              <AnimatedMascot id="mole" size={82} />
              <AnimatedMascot id="bird" size={68} />
            </div>
            <span className="inline-block rounded-full bg-[#dcf8c6] px-4 py-1 text-xs font-extrabold text-[#1e7a3b]">
              📌 {labels.badge}
            </span>
            <h1 className="pk-sticker-title pk-h1-hero">{labels.title}</h1>
            <p className="pk-body-lead mx-auto max-w-2xl font-semibold text-[#2e5370]">
              Cập nhật tin tức chuyển đổi số mầm non, hoạt động tập huấn và thông báo mới nhất từ hệ thống Sota TITKUL.
            </p>
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />

      {/* Underground Crystal Cork Bulletin Board */}
      <SceneSection bgKey="bg06_underground_discovery" className="py-16 sm:py-24">
        <main data-view="news" className="mx-auto max-w-7xl px-4 sm:px-6 space-y-10">
          {items.length > 0 ? (
            <div className="pk-wood-frame">
              <div className="rounded-[24px] bg-[#f4d39b]/88 p-5 sm:p-8">
                <div className="grid gap-7 sm:grid-cols-2 lg:grid-cols-3 data-content">
                  {items.map((item, idx) => {
                    const href = `/${item.slug_vi}`;
                    return (
                      <article
                        key={item.id}
                        className="pk-pinned-note flex flex-col justify-between p-5"
                      >
                        <span
                          aria-hidden="true"
                          className={`pk-washi-tape bg-gradient-to-r ${
                            tapeColors[idx % tapeColors.length]
                          }`}
                        />
                        <div className="space-y-3 pt-2">
                          <a
                            href={href}
                            className="relative block h-48 overflow-hidden rounded-2xl border-2 border-[#ebd09e] bg-white"
                          >
                            <SafeImage
                              src={imagePath(item.photo)}
                              fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK}
                              alt={item.title}
                              className="h-full w-full object-cover transition-transform duration-500 hover:scale-105"
                              loading={idx < 3 ? "eager" : "lazy"}
                            />
                          </a>

                          <div className="flex items-center justify-between text-xs font-extrabold text-[#8c5319]">
                            <time>{formatDate(item.created_at) || "TITKUL Mầm non"}</time>
                            <span aria-hidden="true">⭐</span>
                          </div>

                          <h2 className="pk-display text-xl font-extrabold leading-snug text-[#183b56]">
                            <a href={href} className="hover:text-[#0b6cb8]">
                              {item.title}
                            </a>
                          </h2>

                          {item.summary && (
                            <p className="text-sm font-semibold leading-relaxed text-[#2e5370] line-clamp-3">
                              {cleanProductText(item.summary)}
                            </p>
                          )}
                        </div>

                        <div className="mt-5 pt-3 border-t border-dashed border-[#e5cca0]">
                          <PlayfulButton
                            href={href}
                            variant="candy-ocean"
                            size="sm"
                            icon="paw"
                          >
                            Xem bài viết
                          </PlayfulButton>
                        </div>
                      </article>
                    );
                  })}
                </div>
              </div>
            </div>
          ) : (
            <div className="pk-crystal-card mx-auto max-w-2xl p-10 text-center space-y-4">
              <AnimatedMascot id="squirrel" size={96} />
              <h2 className="pk-display text-2xl font-extrabold text-[#183b56]">
                Chưa có bài viết trong mục {labels.title}
              </h2>
              <p className="text-sm font-semibold text-[#2e5370]">
                Khi quản trị viên đăng bài mới và tích chọn <strong>TITKUL Mầm non</strong> trên Sota, bài viết sẽ xuất hiện ngay trên bảng tin này!
              </p>
              <PlayfulButton href="/" variant="candy-mango" icon="crayon-back">
                Về trang chủ khám phá
              </PlayfulButton>
            </div>
          )}

          {/* Toy Pagination */}
          {totalPages > 1 && (
            <nav aria-label="Phân trang" className="flex flex-wrap justify-center gap-2.5 pt-2 data-content">
              {Array.from({ length: totalPages }, (_, index) => index + 1).map((pageNumber) =>
                pageNumber === page ? (
                  <span
                    key={pageNumber}
                    aria-current="page"
                    className="grid h-12 w-12 place-items-center rounded-2xl border-[3px] border-white bg-[#ffd83d] pk-display text-base font-extrabold text-[#183b56] shadow-[0_4px_0_#b87c00]"
                  >
                    {pageNumber}
                  </span>
                ) : (
                  <a
                    key={pageNumber}
                    href={`${labels.back}?p=${pageNumber}`}
                    className="grid h-12 w-12 place-items-center rounded-2xl border-[3px] border-white bg-[#fffdf6] pk-display text-base font-extrabold text-[#183b56] shadow-[0_4px_0_rgba(24,59,86,0.16)] hover:-translate-y-0.5 transition"
                  >
                    {pageNumber}
                  </a>
                )
              )}
            </nav>
          )}
        </main>
      </SceneSection>

      <SceneTransition variant="underground-to-village" />
      <PreschoolFooter />
    </div>
  );
}

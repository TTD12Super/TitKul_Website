"use client";

import React, { useEffect, useState } from "react";
import { PUBLIC_VIDEO_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicVideo } from "@/lib/publicApi";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import {
  PreschoolVideoCinemaSection,
  resolveVideoEmbed,
  resolveVideoPoster,
} from "@/components/preschool/sections/PreschoolVideoCinemaSection";

export function VideoLibraryPage({
  items,
  total,
  page,
}: {
  items: PublicVideo[];
  total: number;
  page: number;
}) {
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  const pageCount = Math.ceil(total / 10);

  useEffect(() => {
    if (openIndex === null) return;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpenIndex(null);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [openIndex]);

  return (
    <div className="pk-world min-h-screen">
      <SceneSection bgKey="bg01_sky_hero" className="pb-14">
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-8">
          <div className="pk-cloud-card mx-auto max-w-4xl p-6 sm:p-9 text-center space-y-3">
            <AnimatedMascot id="mole" size={88} />
            <span className="inline-block rounded-full bg-[#ffe0d6] px-4 py-1 text-xs font-extrabold text-[#b42318]">
              🎬 Rạp chiếu phim tí hon TITKUL Mầm non
            </span>
            <h1 className="pk-sticker-title pk-h1-hero">
              Khám phá giải pháp qua <span className="text-[#e06d06]">thước phim</span> thực tế
            </h1>
            <p className="pk-body-lead mx-auto max-w-2xl font-semibold text-[#2e5370]">
              Chọn video bạn muốn xem — trình phát chỉ tải khi bạn bấm nút Play để trang luôn mượt mà và không tự động phát ồn ào.
            </p>
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />

      <SceneSection bgKey="bg06_underground_discovery" className="py-16 sm:py-24">
        <main data-view="video" className="mx-auto max-w-7xl px-4 sm:px-6 space-y-14">
          {items.length > 0 ? (
            <>
              <PreschoolVideoCinemaSection videos={items} showViewAllButton={false} />

              <section aria-label="Danh sách toàn bộ video" className="space-y-6 data-content">
                <h2 className="pk-sticker-title--on-dark pk-display text-2xl sm:text-3xl font-extrabold text-center">
                  🎟️ Danh mục tất cả video ({total})
                </h2>
                <div className="grid gap-6 sm:grid-cols-2 lg:grid-cols-3">
                  {items.map((item, index) => (
                    <button
                      key={`${item.title}-${index}`}
                      type="button"
                      onClick={() => setOpenIndex(index)}
                      data-video-title={item.title}
                      data-video-img={resolveVideoPoster(item)}
                      data-video-url={item.video}
                      className="pk-sticker-card group cursor-pointer overflow-hidden p-3.5 text-left"
                    >
                      <span className="relative block aspect-video overflow-hidden rounded-2xl border-2 border-[#ebd09e] bg-slate-900">
                        <SafeImage
                          src={resolveVideoPoster(item)}
                          alt={item.title}
                          fallbackSrc={PUBLIC_VIDEO_IMAGE_FALLBACK}
                          className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                          loading={index === 0 ? "eager" : "lazy"}
                        />
                        <span className="absolute inset-0 grid place-items-center bg-black/20">
                          <span className="grid h-14 w-14 place-items-center rounded-full border-[3px] border-white bg-gradient-to-b from-[#ffd83d] to-[#ff9b35] text-lg font-extrabold text-[#5e2800] shadow-[0_4px_0_#9e4200]">
                            ▶
                          </span>
                        </span>
                      </span>
                      <span className="mt-3 block px-1">
                        <span className="text-xs font-extrabold uppercase text-[#b85200]">
                          Vé #{String((page - 1) * 10 + index + 1).padStart(2, "0")}
                        </span>
                        <strong className="pk-display mt-1 block text-lg font-extrabold leading-snug text-[#183b56] group-hover:text-[#0b6cb8]">
                          {item.title}
                        </strong>
                      </span>
                    </button>
                  ))}
                </div>
              </section>
            </>
          ) : (
            <div className="pk-crystal-card mx-auto max-w-2xl p-10 text-center space-y-3">
              <AnimatedMascot id="mole" size={92} />
              <h2 className="pk-display text-2xl font-extrabold text-[#183b56]">
                Rạp chiếu phim đang chuẩn bị thước phim mới
              </h2>
            </div>
          )}

          {pageCount > 1 && (
            <nav aria-label="Phân trang" className="flex justify-center gap-2.5">
              {Array.from({ length: pageCount }, (_, i) => i + 1).map((n) =>
                n === page ? (
                  <span
                    key={n}
                    aria-current="page"
                    className="grid h-12 w-12 place-items-center rounded-2xl border-[3px] border-white bg-[#ffd83d] pk-display text-base font-extrabold text-[#183b56] shadow-[0_4px_0_#b87c00]"
                  >
                    {n}
                  </span>
                ) : (
                  <a
                    key={n}
                    href={`/video?p=${n}`}
                    className="grid h-12 w-12 place-items-center rounded-2xl border-[3px] border-white bg-[#fffdf6] pk-display text-base font-extrabold text-[#183b56]"
                  >
                    {n}
                  </a>
                )
              )}
            </nav>
          )}
        </main>
      </SceneSection>

      <SceneTransition variant="underground-to-village" />
      <PreschoolFooter />

      {openIndex !== null && items[openIndex] && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label={items[openIndex].title}
          onClick={(e) => {
            if (e.target === e.currentTarget) setOpenIndex(null);
          }}
          className="fixed inset-0 z-[220] flex items-center justify-center bg-[#183b56]/88 backdrop-blur-sm p-4"
        >
          <div className="relative w-full max-w-5xl rounded-[32px] border-4 border-white bg-[#fffdf6] p-4 shadow-2xl">
            <button
              type="button"
              aria-label="Đóng video"
              onClick={() => setOpenIndex(null)}
              className="absolute -right-3 -top-3 z-10 inline-flex h-12 w-12 items-center justify-center rounded-full border-[3px] border-white bg-[#ff6868] text-lg font-extrabold text-white shadow-[0_4px_0_#a62222] cursor-pointer"
            >
              ✕
            </button>
            <div className="relative aspect-video overflow-hidden rounded-2xl bg-black">
              {resolveVideoEmbed(items[openIndex].video) ? (
                <iframe
                  className="absolute inset-0 h-full w-full"
                  src={resolveVideoEmbed(items[openIndex].video) ?? undefined}
                  title={items[openIndex].title}
                  allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                  allowFullScreen
                />
              ) : /\.(mp4|webm|ogg)(?:[?#]|$)/i.test(items[openIndex].video) ? (
                <video
                  className="absolute inset-0 h-full w-full object-contain"
                  controls
                  autoPlay
                  playsInline
                  src={items[openIndex].video}
                />
              ) : (
                <div className="grid h-full w-full place-items-center text-sm font-bold text-white">
                  Video chưa khả dụng
                </div>
              )}
            </div>
            <p className="pt-3 text-center pk-display text-base font-extrabold text-[#183b56]">
              {items[openIndex].title}
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

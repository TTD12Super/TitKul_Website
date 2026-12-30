"use client";

import React, { useEffect, useState } from "react";
import { PUBLIC_VIDEO_IMAGE_FALLBACK, SafeImage } from "@/components/SafeImage";
import type { PublicVideo } from "@/lib/publicApi";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

export function extractYoutubeId(url: string): string | null {
  return (
    url.match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?.*v=|embed\/|shorts\/))([a-zA-Z0-9_-]{11})/)?.[1] ??
    null
  );
}

export function resolveVideoPoster(item: PublicVideo): string {
  const youtubeId = extractYoutubeId(item.video);
  const genericPoster = "/assets/images/titkul/practical/school-training.png";
  if (item.photo && (item.photo !== genericPoster || !youtubeId)) {
    return /^(https?:)?\/\//i.test(item.photo) || item.photo.startsWith("/")
      ? item.photo
      : `/upload/news/${item.photo.split("/").map(encodeURIComponent).join("/")}`;
  }
  return youtubeId ? `https://img.youtube.com/vi/${youtubeId}/hqdefault.jpg` : genericPoster;
}

export function resolveVideoEmbed(url: string): string | null {
  const yt = extractYoutubeId(url);
  if (yt) return `https://www.youtube-nocookie.com/embed/${yt}?autoplay=1&rel=0`;
  const drive = url.match(/drive\.google\.com\/file\/d\/([a-zA-Z0-9_-]+)/)?.[1];
  return drive ? `https://drive.google.com/file/d/${drive}/preview` : null;
}

/**
 * Section 7 — Rạp chiếu phim tí hon (Tiny Crystal Cavern Cinema):
 * - Cartoon TV frame with playful dials & antenna
 * - NO autoplay on page load; full iframe/video player mounts ONLY when user clicks Play!
 * - Fullscreen support, mobile friendly, and selector list of real TITKUL videos.
 */
export function PreschoolVideoCinemaSection({
  videos,
  showViewAllButton = true,
}: {
  videos: PublicVideo[];
  showViewAllButton?: boolean;
}) {
  const [selectedIndex, setSelectedIndex] = useState(0);
  const [playing, setPlaying] = useState(false);

  const activeVideo = videos[selectedIndex] ?? null;

  useEffect(() => {
    setPlaying(false);
  }, [selectedIndex]);

  if (!activeVideo) {
    return null;
  }

  const embedSrc = resolveVideoEmbed(activeVideo.video);
  const isDirectVideoFile = /\.(mp4|webm|ogg)(?:[?#]|$)/i.test(activeVideo.video);

  return (
    <div className="space-y-6">
      <div className="grid gap-7 lg:grid-cols-12 items-center">
        {/* Main Cartoon TV Screen */}
        <div className="lg:col-span-7">
          <div className="relative">
            {/* Cute TV Rabbit-Ear Antenna on top */}
            <div aria-hidden="true" className="mx-auto -mb-2 flex justify-center">
              <svg width="96" height="36" viewBox="0 0 96 36" fill="none">
                <line x1="48" y1="34" x2="24" y2="8" stroke="#FFF3C4" strokeWidth="3.5" strokeLinecap="round" />
                <circle cx="23" cy="7" r="5" fill="#FF6868" stroke="#FFF3C4" strokeWidth="2" />
                <line x1="48" y1="34" x2="72" y2="8" stroke="#FFF3C4" strokeWidth="3.5" strokeLinecap="round" />
                <circle cx="73" cy="7" r="5" fill="#4DE3E8" stroke="#FFF3C4" strokeWidth="2" />
                <path d="M32 36 C34 24, 62 24, 64 36 Z" fill="#E57115" stroke="#FFF3C4" strokeWidth="3" />
              </svg>
            </div>

            <div className="pk-cartoon-tv">
              <div className="relative aspect-video overflow-hidden rounded-[24px] border-4 border-[#fff9e6] bg-[#182635]">
                {!playing ? (
                  <button
                    type="button"
                    onClick={() => setPlaying(true)}
                    aria-label={`Phát video: ${activeVideo.title}`}
                    className="group relative block h-full w-full cursor-pointer text-left focus-visible:outline-none"
                  >
                    <SafeImage
                      src={resolveVideoPoster(activeVideo)}
                      alt={activeVideo.title}
                      fallbackSrc={PUBLIC_VIDEO_IMAGE_FALLBACK}
                      className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
                      loading="lazy"
                    />
                    <div className="absolute inset-0 bg-gradient-to-t from-[#183b56]/70 via-transparent to-transparent" />
                    {/* Big Toy Play Button */}
                    <span className="absolute inset-0 flex items-center justify-center">
                      <span className="inline-flex h-20 w-20 items-center justify-center rounded-full border-4 border-white bg-gradient-to-b from-[#ffd83d] via-[#ff9b35] to-[#f06418] shadow-[0_7px_0_#9e3c00,0_16px_28px_rgba(0,0,0,0.38)] transition-transform duration-200 group-hover:scale-110">
                        <svg width="34" height="34" viewBox="0 0 32 32" fill="none" aria-hidden="true">
                          <polygon points="11,7 26,16 11,25" fill="#FFFDF5" stroke="#7A2E00" strokeWidth="2" strokeLinejoin="round" />
                        </svg>
                      </span>
                    </span>
                    <span className="absolute bottom-3 left-3 right-3 flex items-center justify-between gap-2 rounded-2xl bg-[#fff8e5]/95 px-3.5 py-2 text-xs sm:text-sm font-extrabold text-[#183b56]">
                      <span className="truncate">🎬 {activeVideo.title}</span>
                      <span className="shrink-0 rounded-full bg-[#ff9b35] px-2.5 py-0.5 text-[11px] text-white">
                        Bấm xem
                      </span>
                    </span>
                  </button>
                ) : embedSrc ? (
                  <iframe
                    src={embedSrc}
                    title={activeVideo.title}
                    className="absolute inset-0 h-full w-full"
                    allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
                    allowFullScreen
                  />
                ) : isDirectVideoFile ? (
                  <video
                    src={activeVideo.video}
                    controls
                    autoPlay
                    playsInline
                    className="absolute inset-0 h-full w-full object-contain bg-black"
                  />
                ) : (
                  <div className="grid h-full w-full place-items-center p-6 text-center text-white font-bold">
                    <div>
                      <p>Trình phát nhúng không khả dụng cho định dạng này.</p>
                      <a
                        href={activeVideo.video}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="mt-3 inline-block rounded-full bg-[#ffd83d] px-4 py-2 text-xs font-extrabold text-[#183b56]"
                      >
                        Mở video trong cửa sổ mới ↗
                      </a>
                    </div>
                  </div>
                )}
              </div>

              {/* Cartoon TV Bottom Control Bar with Dials */}
              <div className="mt-2.5 flex items-center justify-between px-2">
                <div className="flex items-center gap-2" aria-hidden="true">
                  <span className="h-3.5 w-3.5 rounded-full bg-[#40b96c] border-2 border-white" />
                  <span className="h-3.5 w-3.5 rounded-full bg-[#ffd83d] border-2 border-white" />
                  <span className="text-xs font-extrabold text-[#fff9e6]">
                    RẠP CHIẾU PHIM TITKUL · #{String(selectedIndex + 1).padStart(2, "0")}
                  </span>
                </div>
                {playing && (
                  <button
                    type="button"
                    onClick={() => setPlaying(false)}
                    className="rounded-full bg-[#fff8e5] px-3 py-1 text-xs font-extrabold text-[#7d491b] hover:bg-white cursor-pointer"
                  >
                    ⏹ Thu trình phát
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>

        {/* Right Column: Ticket Playlist & Mole Mascot */}
        <div className="lg:col-span-5 space-y-3.5">
          <div className="flex items-center gap-3 rounded-3xl border-[3px] border-[#ffe49c] bg-[#fff8e5]/95 px-4 py-3 shadow-md">
            <AnimatedMascot id="mole" size={74} />
            <div>
              <span className="text-[11px] font-extrabold uppercase tracking-wider text-[#b85200]">
                🎟️ Vé xem video thực tế
              </span>
              <p className="pk-display text-lg font-extrabold text-[#183b56]">
                Chọn thước phim nhà trường muốn xem
              </p>
            </div>
          </div>

          <div className="space-y-2.5">
            {videos.slice(0, 4).map((vid, idx) => {
              const isSelected = idx === selectedIndex;
              return (
                <button
                  key={`${vid.title}-${idx}`}
                  type="button"
                  onClick={() => {
                    setSelectedIndex(idx);
                    setPlaying(true);
                  }}
                  className={`flex w-full items-center gap-3 rounded-2xl border-[3px] p-2.5 text-left transition cursor-pointer ${
                    isSelected
                      ? "border-[#ffd83d] bg-[#fffdf6] shadow-[0_6px_0_#b86528] -translate-y-0.5"
                      : "border-white/90 bg-[#fff8e5]/90 hover:bg-white"
                  }`}
                >
                  <div className="relative h-14 w-24 shrink-0 overflow-hidden rounded-xl border border-[#e3c898] bg-slate-100">
                    <SafeImage
                      src={resolveVideoPoster(vid)}
                      alt={vid.title}
                      fallbackSrc={PUBLIC_VIDEO_IMAGE_FALLBACK}
                      className="h-full w-full object-cover"
                      loading="lazy"
                    />
                    <span className="absolute inset-0 grid place-items-center bg-black/20">
                      <span className="grid h-6 w-6 place-items-center rounded-full bg-[#ff9b35] text-[10px] text-white font-bold">
                        ▶
                      </span>
                    </span>
                  </div>
                  <div className="min-w-0 flex-1">
                    <span className="block text-[11px] font-extrabold uppercase text-[#b85200]">
                      Vé #{String(idx + 1).padStart(2, "0")}
                    </span>
                    <strong className="line-clamp-2 text-sm font-extrabold text-[#183b56]">
                      {vid.title}
                    </strong>
                  </div>
                </button>
              );
            })}
          </div>

          {showViewAllButton && (
            <div className="pt-1">
              <PlayfulButton href="/video" variant="wood" icon="toy-play">
                Vào rạp xem tất cả video
              </PlayfulButton>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

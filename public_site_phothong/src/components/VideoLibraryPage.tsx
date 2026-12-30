"use client";

import { useEffect, useState } from "react";
import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { PUBLIC_VIDEO_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicVideo } from "@/lib/publicApi";

function youtubeId(url: string) {
  return url.match(/(?:youtu\.be\/|youtube\.com\/(?:watch\?.*v=|embed\/|shorts\/))([a-zA-Z0-9_-]{11})/)?.[1] ?? null;
}

function videoPoster(item: PublicVideo) {
  if (item.photo) return /^(https?:)?\/\//i.test(item.photo) || item.photo.startsWith("/") ? item.photo : `/upload/news/${item.photo.split("/").map(encodeURIComponent).join("/")}`;
  const id = youtubeId(item.video);
  return id ? `https://img.youtube.com/vi/${id}/hqdefault.jpg` : "/assets/images/titkul/practical/school-training.png";
}

function videoEmbed(url: string) {
  const youtube = youtubeId(url);
  if (youtube) return `https://www.youtube-nocookie.com/embed/${youtube}?autoplay=1&rel=0`;
  const drive = url.match(/drive\.google\.com\/file\/d\/([a-zA-Z0-9_-]+)/)?.[1];
  return drive ? `https://drive.google.com/file/d/${drive}/preview` : null;
}

export function VideoLibraryPage({ items, total, page }: { items: PublicVideo[]; total: number; page: number }) {
  const [openIndex, setOpenIndex] = useState<number | null>(null);
  useEffect(() => {
    if (openIndex === null) return;
    const onKey = (event: KeyboardEvent) => { if (event.key === "Escape") setOpenIndex(null); };
    document.body.classList.add("site-modal-open");
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [openIndex]);
  useEffect(() => { if (openIndex === null) document.body.classList.remove("site-modal-open"); }, [openIndex]);

  const pageCount = Math.ceil(total / 10);
  return <>
    <RebuildHeader />
    <main data-view="video" className="bg-white overflow-x-clip">
      <section className="bg-white tk-dot-light border-b border-tk-line py-16"><div className="max-w-7xl mx-auto px-6"><p className="text-xs font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Thư Viện Video</p><h1 className="tk-hero-title text-4xl sm:text-5xl font-extrabold text-tk-navy">Hoạt động &amp; giải pháp qua video</h1></div></section>
      {items.length ? <section className="max-w-7xl mx-auto px-6 py-16 grid sm:grid-cols-2 lg:grid-cols-3 gap-7 data-content" aria-label="Thư viện video">{items.map((item, index) => <button key={`${item.title}-${index}`} type="button" onClick={() => setOpenIndex(index)} data-video-title={item.title} data-video-img={videoPoster(item)} data-video-url={item.video} className="text-left rounded-2xl overflow-hidden border border-tk-line bg-white shadow-sm hover:shadow-xl transition cursor-pointer group"><span className="relative block aspect-video overflow-hidden"><SafeImage src={videoPoster(item)} alt={item.title} fallbackSrc={PUBLIC_VIDEO_IMAGE_FALLBACK} className="w-full h-full object-cover group-hover:scale-105 transition duration-500" loading={index === 0 ? "eager" : "lazy"} /><span className="absolute inset-0 grid place-items-center bg-black/15"><span className="w-12 h-12 rounded-full bg-tk-red text-white grid place-items-center shadow-lg" aria-hidden="true">▶</span></span></span><span className="block p-5"><span className="text-[10px] font-bold text-tk-blue uppercase">Video / {String((page - 1) * 10 + index + 1).padStart(2, "0")}</span><strong className="mt-1 block text-base font-extrabold text-tk-navy">{item.title}</strong></span></button>)}</section> : <section className="max-w-7xl mx-auto px-6 py-16"><div className="rounded-2xl border border-dashed border-slate-300 bg-tk-mist p-12 text-center"><h2 className="text-xl font-bold text-tk-navy">Chưa có video</h2></div></section>}
      {pageCount > 1 && <nav aria-label="Phân trang" className="max-w-7xl mx-auto px-6 pb-14 flex justify-center gap-2">{Array.from({ length: pageCount }, (_, index) => index + 1).map((n) => n === page ? <span key={n} aria-current="page" className="w-10 h-10 rounded-xl bg-tk-blue text-white text-sm font-bold grid place-items-center">{n}</span> : <a key={n} href={`/video?p=${n}`} className="w-10 h-10 rounded-xl border border-tk-line bg-white text-tk-navy text-sm font-semibold grid place-items-center">{n}</a>)}</nav>}
    </main>
    {openIndex !== null && <div role="dialog" aria-modal="true" aria-label={items[openIndex]?.title ?? "Video"} onClick={(event) => { if (event.target === event.currentTarget) setOpenIndex(null); }} className="fixed inset-0 z-[220] flex items-center justify-center bg-tk-navy/80 backdrop-blur-md p-4"><div className="relative max-w-5xl w-full rounded-3xl bg-white p-3 shadow-2xl"><button type="button" aria-label="Đóng video" onClick={() => setOpenIndex(null)} className="absolute -top-3 -right-3 z-10 w-10 h-10 rounded-full bg-white text-tk-navy shadow-lg text-xl hover:bg-tk-red hover:text-white transition">×</button><div className="relative aspect-video overflow-hidden rounded-2xl bg-black">{videoEmbed(items[openIndex]?.video ?? "") ? <iframe className="absolute inset-0 h-full w-full" src={videoEmbed(items[openIndex]?.video ?? "") ?? undefined} title={items[openIndex]?.title} allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowFullScreen /> : /.(mp4|webm|ogg)(?:[?#]|$)/i.test(items[openIndex]?.video ?? "") ? <video className="absolute inset-0 h-full w-full object-contain" controls autoPlay playsInline src={items[openIndex]?.video} /> : <div className="grid h-full w-full place-items-center text-sm font-bold text-white">Video chưa khả dụng</div>}</div><p className="px-3 pt-3 pb-1 text-center text-sm font-bold text-tk-navy">{items[openIndex]?.title}</p></div></div>}
    <SiteFooter />
  </>;
}

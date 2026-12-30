import React from "react";
import { PUBLIC_PRODUCT_MEDIA_FALLBACK, SafeImage } from "@/components/SafeImage";

export function StorybookLaptopMockup({
  src,
  alt,
  caption = "Website Quản Lý Trường Mầm Non TITKUL",
  className = "",
}: {
  src: string;
  alt: string;
  caption?: string;
  className?: string;
}) {
  return (
    <div className={`relative mx-auto w-full min-w-0 max-w-[540px] select-none ${className}`}>
      {/* Soft ground shadow so device blends naturally into the meadow / cloud island (Section 10.1) */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-4 left-6 right-6 h-8 rounded-full bg-[#183b56]/22 blur-md"
      />
      {/* Toy-crafted sunny bezel monitor */}
      <div className="relative min-w-0 overflow-hidden rounded-[24px] sm:rounded-[28px] border-4 border-[#fff6d6] bg-gradient-to-b from-[#36b6ff] to-[#1279d1] p-2 sm:p-2.5 shadow-[0_10px_0_#0b5191,0_22px_40px_rgba(11,53,94,0.28)]">
        {/* Top browser toy bar */}
        <div className="mb-2 flex min-w-0 items-center justify-between gap-2 overflow-hidden rounded-2xl bg-[#fff8e5] px-2.5 sm:px-3 py-1.5">
          <div className="flex shrink-0 items-center gap-1.5" aria-hidden="true">
            <span className="h-2.5 w-2.5 sm:h-3 sm:w-3 rounded-full bg-[#ff6868] border border-[#c93838]" />
            <span className="h-2.5 w-2.5 sm:h-3 sm:w-3 rounded-full bg-[#ffd83d] border border-[#c79a08]" />
            <span className="h-2.5 w-2.5 sm:h-3 sm:w-3 rounded-full bg-[#40b96c] border border-[#1d8543]" />
          </div>
          <span className="min-w-0 flex-1 truncate text-center text-[10px] sm:text-[11px] font-extrabold text-[#183b56]">
            {caption}
          </span>
          <span className="h-2.5 w-2.5 shrink-0 rounded-full bg-[#65d5ff]" aria-hidden="true" />
        </div>
        <div className="overflow-hidden rounded-[18px] border-2 border-white bg-white">
          <SafeImage
            src={src}
            fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK}
            alt={alt}
            className="w-full aspect-[16/10] object-cover object-top"
          />
        </div>
      </div>
      {/* Toy laptop base stand */}
      <div
        aria-hidden="true"
        className="relative mx-auto -mt-1 h-4 w-[92%] rounded-b-2xl border-x-4 border-b-4 border-[#fff6d6] bg-gradient-to-r from-[#ffd83d] via-[#ffe985] to-[#ffd83d] shadow-[0_5px_0_#c28c0e]"
      />
    </div>
  );
}

export function StorybookPhoneMockup({
  src,
  alt,
  badge = "Zalo MiniApp",
  className = "",
}: {
  src: string;
  alt: string;
  badge?: string;
  className?: string;
}) {
  return (
    <div className={`relative inline-block select-none ${className}`}>
      <div
        aria-hidden="true"
        className="pointer-events-none absolute -bottom-3 left-3 right-3 h-6 rounded-full bg-[#183b56]/24 blur-md"
      />
      <div className="relative w-[154px] sm:w-[198px] max-w-full rounded-[30px] sm:rounded-[34px] border-4 border-[#fff7dc] bg-gradient-to-b from-[#ff9b35] to-[#e46c0a] p-2 shadow-[0_9px_0_#9e4500,0_18px_32px_rgba(68,31,4,0.28)]">
        {/* Speaker notch */}
        <div className="mx-auto mb-1.5 flex items-center justify-center gap-1.5">
          <span className="h-1.5 w-10 rounded-full bg-[#fff5d1]" aria-hidden="true" />
        </div>
        <div className="overflow-hidden rounded-[24px] border-2 border-white bg-white">
          <SafeImage
            src={src}
            fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK}
            alt={alt}
            className="w-full aspect-[9/18.5] object-cover object-top"
          />
        </div>
        {badge && (
          <span className="absolute -top-3 -right-3 rounded-full border-2 border-white bg-[#40b96c] px-2.5 py-0.5 text-[11px] font-extrabold text-white shadow-md">
            {badge}
          </span>
        )}
      </div>
    </div>
  );
}

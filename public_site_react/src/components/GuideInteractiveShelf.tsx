"use client";

import React, { useMemo, useState } from "react";
import { SafeImage } from "./SafeImage";
import type { GuideProductKey } from "@/lib/guideClassification";

export type EnrichedGuideResource = {
  product: GuideProductKey;
  audience: string;
  title: string;
  href: string;
  format: string;
  summary?: string;
  photo?: string;
  available?: boolean;
};

export const GUIDE_PRODUCT_META: Record<
  GuideProductKey,
  {
    name: string;
    shortLabel: string;
    accentBg: string;
    accentText: string;
    accentBorder: string;
  }
> = {
  website: {
    name: "Website Quản Lý Trường Học",
    shortLabel: "Hệ thống Quản trị Web",
    accentBg: "bg-sky-50",
    accentText: "text-[#1267CC]",
    accentBorder: "border-sky-200",
  },
  miniapp: {
    name: "TITKUL Zalo MiniApp",
    shortLabel: "Ứng dụng kết nối Zalo",
    accentBg: "bg-amber-50",
    accentText: "text-amber-700",
    accentBorder: "border-amber-200",
  },
  hdschool: {
    name: "Ứng dụng HDSchool",
    shortLabel: "Quản lý Phổ thông",
    accentBg: "bg-indigo-50",
    accentText: "text-indigo-700",
    accentBorder: "border-indigo-200",
  },
  h2school: {
    name: "Ứng dụng H2School",
    shortLabel: "Quản lý Mầm non",
    accentBg: "bg-emerald-50",
    accentText: "text-emerald-700",
    accentBorder: "border-emerald-200",
  },
};

function detectLevelBadge(title: string): string | null {
  const lower = title.toLocaleLowerCase("vi-VN");
  if (lower.includes("mầm non") || lower.includes("mam non")) return "Cấp Mầm non";
  if (lower.includes("tiểu học") || lower.includes("tieu hoc")) return "Cấp Tiểu học";
  if (lower.includes("thcs") || lower.includes("thpt")) return "Cấp THCS – THPT";
  return null;
}

function FormatTile({ format, disabled = false }: { format: string; disabled?: boolean }) {
  const upper = (format || "PDF").toUpperCase();
  const isVideo = upper === "VIDEO";
  const isWord = upper === "WORD";

  if (disabled) {
    return (
      <span className="flex h-14 w-14 shrink-0 flex-col items-center justify-center gap-0.5 rounded-2xl border border-slate-200 bg-slate-100 text-slate-400">
        <span className="text-[10px] font-extrabold uppercase">{upper}</span>
      </span>
    );
  }

  if (isVideo) {
    return (
      <span className="flex h-14 w-14 shrink-0 flex-col items-center justify-center gap-1 rounded-2xl bg-gradient-to-br from-[#E11D48] to-[#F97316] text-white shadow-[0_6px_16px_rgba(225,29,72,0.26)] transition-transform duration-200 group-hover:scale-105">
        <svg viewBox="0 0 24 24" className="h-5 w-5 fill-current" aria-hidden="true">
          <path d="M8 6.82v10.36c0 .79.87 1.27 1.54.84l8.14-5.18a1 1 0 0 0 0-1.69L9.54 5.98A.998.998 0 0 0 8 6.82Z" />
        </svg>
        <span className="text-[9px] font-extrabold tracking-wider uppercase leading-none">VIDEO</span>
      </span>
    );
  }

  if (isWord) {
    return (
      <span className="flex h-14 w-14 shrink-0 flex-col items-center justify-center gap-1 rounded-2xl bg-gradient-to-br from-[#4F46E5] to-[#2563EB] text-white shadow-[0_6px_16px_rgba(79,70,229,0.24)] transition-transform duration-200 group-hover:scale-105">
        <svg viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-current stroke-[2]" aria-hidden="true">
          <path strokeLinecap="round" strokeLinejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
          <path strokeLinecap="round" strokeLinejoin="round" d="M14 2v6h6M8 13h8M8 17h5" />
        </svg>
        <span className="text-[9px] font-extrabold tracking-wider uppercase leading-none">WORD</span>
      </span>
    );
  }

  return (
    <span className="flex h-14 w-14 shrink-0 flex-col items-center justify-center gap-1 rounded-2xl bg-gradient-to-br from-[#1267CC] to-[#0284C7] text-white shadow-[0_6px_16px_rgba(18,103,204,0.25)] transition-transform duration-200 group-hover:scale-105">
      <svg viewBox="0 0 24 24" className="h-5 w-5 fill-none stroke-current stroke-[2]" aria-hidden="true">
        <path strokeLinecap="round" strokeLinejoin="round" d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z" />
        <path strokeLinecap="round" strokeLinejoin="round" d="M14 2v6h6M9 13h6M9 17h4" />
      </svg>
      <span className="text-[9px] font-extrabold tracking-wider uppercase leading-none">{upper}</span>
    </span>
  );
}

export function GuideItemCard({
  resource,
  showProductLabel = false,
}: {
  resource: EnrichedGuideResource;
  showProductLabel?: boolean;
}) {
  const isDisabled = resource.available === false;
  const isVideo = resource.format.toLowerCase() === "video";
  const levelBadge = detectLevelBadge(resource.title);
  const meta = GUIDE_PRODUCT_META[resource.product];

  const inner = (
    <>
      {resource.photo ? (
        <span className="relative block h-36 w-full overflow-hidden border-b border-slate-100 bg-slate-50">
          <SafeImage
            src={resource.photo}
            alt={resource.title}
            className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105"
            loading="lazy"
          />
        </span>
      ) : null}

      <span className="flex w-full items-center gap-4 p-4 sm:p-5">
        <FormatTile format={resource.format} disabled={isDisabled} />

        <span className="min-w-0 flex-1 space-y-1.5">
          <span className="flex flex-wrap items-center gap-1.5">
            <span
              className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-bold ${
                isVideo
                  ? "bg-rose-50 text-[#E11D48] border border-rose-200/70"
                  : "bg-sky-50 text-[#1267CC] border border-sky-200/70"
              }`}
            >
              {resource.audience}
            </span>
            {levelBadge && (
              <span className="inline-flex items-center rounded-full border border-amber-200/80 bg-amber-50 px-2.5 py-0.5 text-[11px] font-bold text-amber-800">
                {levelBadge}
              </span>
            )}
          </span>

          <strong
            className={`block text-[15px] sm:text-base font-extrabold leading-snug transition-colors ${
              isDisabled
                ? "text-slate-500"
                : isVideo
                  ? "text-[#071B43] group-hover:text-[#E11D48]"
                  : "text-[#071B43] group-hover:text-[#1267CC]"
            }`}
          >
            {resource.title}
          </strong>

          {resource.summary ? (
            <small className="block text-xs leading-relaxed text-slate-500 line-clamp-2">
              {resource.summary}
            </small>
          ) : showProductLabel && meta ? (
            <small className="block text-xs font-semibold text-slate-500">
              {meta.name}
            </small>
          ) : null}

          {isDisabled && (
            <small className="block text-[11px] font-semibold text-[#E11D48]">
              Tệp chưa có trên máy chủ hiện tại
            </small>
          )}
        </span>

        <span
          aria-hidden="true"
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-3 py-1.5 text-xs font-extrabold transition-all ${
            isDisabled
              ? "bg-slate-100 text-slate-400"
              : isVideo
                ? "bg-rose-50 text-[#E11D48] group-hover:bg-[#E11D48] group-hover:text-white group-hover:translate-x-0.5"
                : "bg-sky-50 text-[#1267CC] group-hover:bg-[#1267CC] group-hover:text-white group-hover:translate-x-0.5"
          }`}
        >
          <span className="hidden sm:inline">{isDisabled ? "Chưa sẵn sàng" : isVideo ? "Xem Video" : `Mở ${resource.format}`}</span>
          <span>{isDisabled ? "—" : isVideo ? "▶" : "↗"}</span>
        </span>
      </span>
    </>
  );

  if (isDisabled) {
    return (
      <div
        aria-disabled="true"
        className="group flex flex-col overflow-hidden rounded-2xl border border-dashed border-slate-300 bg-slate-50/80"
      >
        {inner}
      </div>
    );
  }

  return (
    <a
      href={resource.href}
      target="_blank"
      rel="noopener noreferrer"
      className={`group relative flex flex-col overflow-hidden rounded-2xl border border-slate-200/90 bg-white shadow-[0_4px_18px_rgba(7,27,67,0.05)] transition-all duration-200 hover:-translate-y-1 ${
        isVideo
          ? "hover:border-[#E11D48]/45 hover:shadow-[0_14px_30px_rgba(225,29,72,0.12)]"
          : "hover:border-[#1267CC]/45 hover:shadow-[0_14px_30px_rgba(18,103,204,0.12)]"
      }`}
    >
      {inner}
    </a>
  );
}

/**
 * Khối tra cứu & lọc nhanh các mục HDSD (tương tự khối kệ sách tương tác bên Website Mầm non,
 * được chuẩn hóa theo ngôn ngữ thiết kế sắc nét của Website TITKUL chính).
 */
export function GuideInteractiveShelf({
  resources,
}: {
  resources: EnrichedGuideResource[];
}) {
  const usable = useMemo(
    () => resources.filter((r) => r.available !== false && Boolean(r.href?.trim())),
    [resources]
  );

  const availableProducts = useMemo(() => {
    const order: GuideProductKey[] = ["website", "miniapp", "hdschool", "h2school"];
    return order.filter((k) => usable.some((r) => r.product === k));
  }, [usable]);

  const [selectedProduct, setSelectedProduct] = useState<"all" | GuideProductKey>("all");
  const [selectedAudience, setSelectedAudience] = useState<string>("all");
  const [query, setQuery] = useState("");

  const productScoped = useMemo(
    () =>
      selectedProduct === "all"
        ? usable
        : usable.filter((r) => r.product === selectedProduct),
    [selectedProduct, usable]
  );

  const availableAudiences = useMemo(
    () => [...new Set(productScoped.map((r) => r.audience))],
    [productScoped]
  );

  const effectiveAudience =
    selectedAudience !== "all" && availableAudiences.includes(selectedAudience)
      ? selectedAudience
      : "all";

  const filtered = useMemo(() => {
    const q = query.trim().toLocaleLowerCase("vi-VN");
    return productScoped.filter((r) => {
      if (effectiveAudience !== "all" && r.audience !== effectiveAudience) return false;
      if (!q) return true;
      return `${r.title} ${r.audience} ${r.format} ${r.summary ?? ""}`
        .toLocaleLowerCase("vi-VN")
        .includes(q);
    });
  }, [productScoped, effectiveAudience, query]);

  if (usable.length === 0) return null;

  return (
    <section
      aria-label="Tra cứu nhanh tài liệu hướng dẫn sử dụng"
      className="rounded-3xl border border-slate-200/90 bg-gradient-to-b from-[#F4F8FD] via-white to-white p-6 sm:p-8 shadow-[0_14px_40px_rgba(7,27,67,0.06)] space-y-6"
    >
      {/* Top Bar: Title & Instant Search */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5 border-b border-slate-200/80 pb-5">
        <div className="flex items-start sm:items-center gap-4">
          <span
            aria-hidden="true"
            className="grid h-13 w-13 shrink-0 place-items-center rounded-2xl bg-gradient-to-br from-[#1267CC] to-[#0284C7] text-white shadow-[0_8px_20px_rgba(18,103,204,0.25)]"
          >
            <svg viewBox="0 0 24 24" className="h-6 w-6 fill-none stroke-current stroke-[2]">
              <path
                strokeLinecap="round"
                strokeLinejoin="round"
                d="M12 6.253v13m0-13C10.832 5.477 9.246 5 7.5 5S4.168 5.477 3 6.253v13C4.168 18.477 5.754 18 7.5 18s3.332.477 4.5 1.253m0-13C13.168 5.477 14.754 5 16.5 5c1.747 0 3.332.477 4.5 1.253v13C19.832 18.477 18.247 18 16.5 18c-1.746 0-3.332.477-4.5 1.253"
              />
            </svg>
          </span>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#1267CC]/10 px-3 py-0.5 text-[11px] font-extrabold uppercase tracking-wider text-[#1267CC]">
                Tra cứu nhanh HDSD
              </span>
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-bold text-slate-600">
                {usable.length} tài liệu &amp; video
              </span>
            </div>
            <h2 className="mt-1 text-xl sm:text-2xl font-extrabold text-[#071B43]">
              Tài liệu &amp; Video Hướng dẫn sử dụng
            </h2>
            <p className="mt-0.5 text-xs sm:text-sm text-slate-500">
              Lọc nhanh theo sản phẩm, nhóm người dùng hoặc nhập từ khóa cấp học cần tìm.
            </p>
          </div>
        </div>

        <div className="relative w-full lg:w-80">
          <label className="sr-only" htmlFor="tk-guide-search">
            Tìm nhanh tài liệu hướng dẫn
          </label>
          <svg
            viewBox="0 0 24 24"
            aria-hidden="true"
            className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400 fill-none stroke-current stroke-[2.2]"
          >
            <circle cx="11" cy="11" r="7" />
            <path strokeLinecap="round" d="m20 20-3.5-3.5" />
          </svg>
          <input
            id="tk-guide-search"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.currentTarget.value)}
            placeholder="Tìm tài liệu (Tiểu học, MiniApp...)"
            className="w-full rounded-2xl border border-slate-200 bg-white py-2.5 pl-10 pr-8 text-sm font-medium text-[#071B43] placeholder:text-slate-400 shadow-xs transition focus:border-[#1267CC] focus:outline-none focus:ring-3 focus:ring-[#1267CC]/15"
          />
          {query && (
            <button
              type="button"
              onClick={() => setQuery("")}
              aria-label="Xóa từ khóa"
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-full p-1 text-xs font-bold text-slate-400 hover:bg-slate-100 hover:text-slate-700 cursor-pointer"
            >
              ✕
            </button>
          )}
        </div>
      </div>

      {/* Product Filter Tabs */}
      {availableProducts.length > 1 && (
        <div className="flex flex-wrap items-center gap-2.5" role="tablist" aria-label="Lọc theo sản phẩm">
          <button
            type="button"
            role="tab"
            aria-selected={selectedProduct === "all"}
            onClick={() => {
              setSelectedProduct("all");
              setSelectedAudience("all");
            }}
            className={`min-h-[42px] rounded-xl border px-4 py-2 text-xs sm:text-sm font-extrabold transition cursor-pointer ${
              selectedProduct === "all"
                ? "border-[#071B43] bg-[#071B43] text-white shadow-[0_6px_16px_rgba(7,27,67,0.2)]"
                : "border-slate-200 bg-white text-slate-700 hover:border-[#1267CC]/50 hover:text-[#1267CC]"
            }`}
          >
            Tất cả sản phẩm ({usable.length})
          </button>

          {availableProducts.map((pKey) => {
            const count = usable.filter((r) => r.product === pKey).length;
            const active = selectedProduct === pKey;
            return (
              <button
                key={pKey}
                type="button"
                role="tab"
                aria-selected={active}
                onClick={() => {
                  setSelectedProduct(pKey);
                  setSelectedAudience("all");
                }}
                className={`min-h-[42px] rounded-xl border px-4 py-2 text-xs sm:text-sm font-extrabold transition cursor-pointer ${
                  active
                    ? "border-[#1267CC] bg-[#1267CC] text-white shadow-[0_6px_16px_rgba(18,103,204,0.24)]"
                    : "border-slate-200 bg-white text-slate-700 hover:border-[#1267CC]/50 hover:text-[#1267CC]"
                }`}
              >
                {GUIDE_PRODUCT_META[pKey]?.name ?? pKey} ({count})
              </button>
            );
          })}
        </div>
      )}

      {/* Audience Filter Pills */}
      {availableAudiences.length > 1 && (
        <div className="flex flex-wrap items-center gap-2" aria-label="Lọc theo đối tượng sử dụng">
          <button
            type="button"
            onClick={() => setSelectedAudience("all")}
            className={`inline-flex min-h-[38px] items-center rounded-full px-3.5 py-1.5 text-xs font-bold transition cursor-pointer ${
              effectiveAudience === "all"
                ? "bg-sky-100 text-[#1267CC] ring-1 ring-[#1267CC]/30"
                : "bg-slate-100 text-slate-600 hover:bg-slate-200/70"
            }`}
          >
            Mọi đối tượng ({productScoped.length})
          </button>
          {availableAudiences.map((aud) => {
            const audCount = productScoped.filter((r) => r.audience === aud).length;
            const active = effectiveAudience === aud;
            return (
              <button
                key={aud}
                type="button"
                onClick={() => setSelectedAudience(aud)}
                className={`inline-flex min-h-[38px] items-center rounded-full px-3.5 py-1.5 text-xs font-bold transition cursor-pointer ${
                  active
                    ? "bg-sky-100 text-[#1267CC] ring-1 ring-[#1267CC]/30"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200/70"
                }`}
              >
                {aud} ({audCount})
              </button>
            );
          })}
        </div>
      )}

      {/* Filtered HDSD Items Grid */}
      {filtered.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((item) => (
            <GuideItemCard
              key={`${item.product}|${item.href}|${item.title}`}
              resource={item}
              showProductLabel
            />
          ))}
        </div>
      ) : (
        <div className="rounded-2xl border border-dashed border-slate-300 bg-slate-50 p-6 text-center text-sm font-semibold text-slate-600">
          Không tìm thấy tài liệu khớp từ khóa “{query}”.{" "}
          <button
            type="button"
            onClick={() => {
              setQuery("");
              setSelectedProduct("all");
              setSelectedAudience("all");
            }}
            className="font-extrabold text-[#1267CC] underline cursor-pointer"
          >
            Xem lại toàn bộ tài liệu
          </button>
        </div>
      )}
    </section>
  );
}

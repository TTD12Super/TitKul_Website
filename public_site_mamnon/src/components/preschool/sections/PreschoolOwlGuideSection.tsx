"use client";

import React, { useMemo, useState } from "react";
import type { GuideResource, GuideProductKey } from "@/components/GuideLibraryPage";
import { shouldDisplayGuideResource } from "@/lib/guideClassification";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

const PRODUCT_LABELS: Record<GuideProductKey, { label: string; color: string }> = {
  website: { label: "Website Quản Lý Trường Học", color: "#C9F0FF" },
  miniapp: { label: "TITKUL Zalo MiniApp", color: "#FFE89E" },
  h2school: { label: "Ứng dụng H2School", color: "#DCF8C6" },
  hdschool: { label: "Ứng dụng HDSchool", color: "#EAE0FF" },
};

/**
 * Section 8 — Góc học tập của Cú mèo (Owl's Study Library):
 * Strictly follows Section 10.8 rules:
 * - Filterable by Product & Audience + Search box
 * - NEVER renders empty groups
 * - NEVER displays "Đang cập nhật"
 * - NEVER invents fake guide files or shows zero-match filter pills!
 */
export function PreschoolOwlGuideSection({
  resources,
  showFullLibraryLink = true,
}: {
  resources: GuideResource[];
  showFullLibraryLink?: boolean;
}) {
  const usableResources = useMemo(
    () =>
      resources.filter(
        (r) => shouldDisplayGuideResource(r) && Boolean(r.href?.trim())
      ),
    [resources]
  );

  const availableProducts = useMemo(() => {
    const keys: GuideProductKey[] = ["website", "miniapp", "h2school", "hdschool"];
    return keys.filter((k) => usableResources.some((r) => r.product === k));
  }, [usableResources]);

  const [selectedProduct, setSelectedProduct] = useState<"all" | GuideProductKey>("all");
  const [selectedAudience, setSelectedAudience] = useState<string>("all");
  const [query, setQuery] = useState("");

  const productScoped = useMemo(
    () =>
      selectedProduct === "all"
        ? usableResources
        : usableResources.filter((r) => r.product === selectedProduct),
    [selectedProduct, usableResources]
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
      return `${r.title} ${r.audience} ${r.format}`.toLocaleLowerCase("vi-VN").includes(q);
    });
  }, [productScoped, effectiveAudience, query]);

  if (usableResources.length === 0) {
    return null;
  }

  return (
    <div className="pk-crystal-card p-6 sm:p-8 space-y-6">
      {/* Bookshelf Header with Owl Mascot & Search Input */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5 border-b-2 border-dashed border-[#e8cfa3] pb-5">
        <div className="flex items-center gap-4">
          <AnimatedMascot id="owl" size={94} label="Cú mèo thông thái hướng dẫn sử dụng" />
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#eae0ff] px-3 py-1 text-xs font-extrabold text-[#4c2889]">
              🦉 Thư viện học tập của Cú Mèo
            </span>
            <h3 className="pk-display mt-1.5 text-2xl sm:text-3xl font-extrabold text-[#183b56]">
              Tài liệu &amp; Video Hướng dẫn sử dụng
            </h3>
            <p className="text-sm font-semibold text-[#2e5370]">
              Phân loại rõ theo sản phẩm và nhóm người dùng thực tế tại trường mầm non.
            </p>
          </div>
        </div>

        <div className="w-full lg:w-80">
          <label className="sr-only" htmlFor="pk-guide-search">
            Tìm nhanh tài liệu hướng dẫn
          </label>
          <input
            id="pk-guide-search"
            type="search"
            value={query}
            onChange={(e) => setQuery(e.currentTarget.value)}
            placeholder="🔍 Tìm tài liệu (Mầm non, Zalo...)"
            className="pk-input"
          />
        </div>
      </div>

      {/* Product Bookmark Tabs (only rendered for products that actually have resources!) */}
      {availableProducts.length > 1 && (
        <div className="flex flex-wrap items-center gap-2" role="tablist" aria-label="Lọc theo sản phẩm">
          <button
            type="button"
            role="tab"
            aria-selected={selectedProduct === "all"}
            onClick={() => {
              setSelectedProduct("all");
              setSelectedAudience("all");
            }}
            className={`min-h-[44px] rounded-2xl border-2 px-4 py-2 text-xs sm:text-sm font-extrabold transition cursor-pointer ${
              selectedProduct === "all"
                ? "border-[#183b56] bg-[#ffd83d] text-[#183b56] shadow-[0_4px_0_#b87c00]"
                : "border-[#e2cba0] bg-white text-[#2e5370] hover:bg-[#fff8e5]"
            }`}
          >
            📚 Tất cả sản phẩm ({usableResources.length})
          </button>

          {availableProducts.map((pKey) => {
            const count = usableResources.filter((r) => r.product === pKey).length;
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
                style={active ? { backgroundColor: PRODUCT_LABELS[pKey].color } : undefined}
                className={`min-h-[44px] rounded-2xl border-2 px-4 py-2 text-xs sm:text-sm font-extrabold transition cursor-pointer ${
                  active
                    ? "border-[#183b56] text-[#183b56] shadow-[0_4px_0_rgba(24,59,86,0.22)]"
                    : "border-[#e2cba0] bg-white text-[#2e5370] hover:bg-[#fff8e5]"
                }`}
              >
                {PRODUCT_LABELS[pKey].label} ({count})
              </button>
            );
          })}
        </div>
      )}

      {/* Audience Filter Chips (only non-empty audiences, min 44x44px hit target!) */}
      {availableAudiences.length > 1 && (
        <div className="flex flex-wrap items-center gap-2" aria-label="Lọc theo đối tượng sử dụng">
          <button
            type="button"
            onClick={() => setSelectedAudience("all")}
            className={`inline-flex min-h-[44px] items-center rounded-full px-4 py-2 text-xs sm:text-sm font-extrabold transition cursor-pointer ${
              effectiveAudience === "all"
                ? "bg-[#209cee] text-white shadow-[0_3px_0_#0b6cb8]"
                : "bg-[#fff4d6] text-[#5e371e] hover:bg-[#ffe8ad]"
            }`}
          >
            Mọi đối tượng ({productScoped.length})
          </button>
          {availableAudiences.map((aud) => {
            const audCount = productScoped.filter((r) => r.audience === aud).length;
            return (
              <button
                key={aud}
                type="button"
                onClick={() => setSelectedAudience(aud)}
                className={`inline-flex min-h-[44px] items-center rounded-full px-4 py-2 text-xs sm:text-sm font-extrabold transition cursor-pointer ${
                  effectiveAudience === aud
                    ? "bg-[#209cee] text-white shadow-[0_3px_0_#0b6cb8]"
                    : "bg-[#fff4d6] text-[#5e371e] hover:bg-[#ffe8ad]"
                }`}
              >
                {aud} ({audCount})
              </button>
            );
          })}
        </div>
      )}

      {/* Illustrated Notebook Cards Grid */}
      {filtered.length > 0 ? (
        <div className="grid gap-4 md:grid-cols-2">
          {filtered.map((item) => {
            const isVideo = item.format.toLowerCase() === "video";
            return (
              <a
                key={`${item.product}|${item.href}|${item.title}`}
                href={item.href}
                target="_blank"
                rel="noopener noreferrer"
                className="group flex items-center gap-4 rounded-2xl border-[3px] border-[#f0d9ab] bg-[#fffdf7] p-4 shadow-[0_5px_0_rgba(140,83,32,0.14)] transition hover:-translate-y-1 hover:border-[#209cee]"
              >
                <span
                  className={`grid h-13 w-13 shrink-0 place-items-center rounded-2xl border-2 border-white text-xs font-extrabold shadow-xs ${
                    isVideo
                      ? "bg-gradient-to-b from-[#ff9b35] to-[#e46c0a] text-white"
                      : "bg-gradient-to-b from-[#65d5ff] to-[#209cee] text-white"
                  }`}
                >
                  {isVideo ? (
                    <span className="flex flex-col items-center justify-center gap-0.5 leading-none">
                      <span aria-hidden="true">🎬</span>
                      <span>VIDEO</span>
                    </span>
                  ) : `📄 ${item.format}`}
                </span>
                <span className="min-w-0 flex-1">
                  <span className="inline-block rounded-full bg-[#fff1c2] px-2.5 py-0.5 text-[11px] font-extrabold text-[#7d491b]">
                    {item.audience}
                  </span>
                  <strong className="mt-1 block text-sm sm:text-base font-extrabold leading-snug text-[#183b56] group-hover:text-[#0b6cb8]">
                    {item.title}
                  </strong>
                  <small className="mt-0.5 block text-xs font-bold text-[#4a6b84]">
                    {PRODUCT_LABELS[item.product]?.label}
                  </small>
                </span>
                <span
                  aria-hidden="true"
                  className="grid h-9 w-9 shrink-0 place-items-center rounded-full bg-[#eef9ff] font-extrabold text-[#0b6cb8] transition-transform group-hover:translate-x-1"
                >
                  ↗
                </span>
              </a>
            );
          })}
        </div>
      ) : (
        <div className="rounded-2xl border-2 border-dashed border-[#e0c48e] bg-[#fff8e5] p-6 text-center text-sm font-bold text-[#5e371e]">
          Không tìm thấy tài liệu khớp từ khóa “{query}”.{" "}
          <button
            type="button"
            onClick={() => setQuery("")}
            className="text-[#1267cc] underline cursor-pointer"
          >
            Xem lại toàn bộ kệ sách
          </button>
        </div>
      )}

      {showFullLibraryLink && (
        <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
          <PlayfulButton href="/huong-dan-su-dung" variant="candy-ocean" icon="book">
            Mở toàn bộ Thư viện HDSD
          </PlayfulButton>
          <span className="text-xs font-bold text-[#4a6b84]">
            Bấm vào từng cuốn tài liệu để mở xem hoặc tải trực tiếp
          </span>
        </div>
      )}
    </div>
  );
}

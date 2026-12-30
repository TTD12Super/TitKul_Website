"use client";

import React, { useEffect, useState } from "react";
import { usePathname } from "next/navigation";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

type NavItem = {
  label: string;
  href: string;
  icon: "home" | "product" | "story" | "news" | "video" | "guide";
  accentBg: string;
};

const NAV_ITEMS: readonly NavItem[] = [
  { label: "Trang chủ", href: "/", icon: "home", accentBg: "#FFE89E" },
  { label: "Sản phẩm", href: "/san-pham", icon: "product", accentBg: "#C9F0FF" },
  { label: "Câu chuyện", href: "/case-study", icon: "story", accentBg: "#FFE2BF" },
  { label: "Tin tức", href: "/tin-tuc", icon: "news", accentBg: "#DCF8C6" },
  { label: "Video", href: "/video", icon: "video", accentBg: "#FFE0D6" },
  { label: "HDSD", href: "/huong-dan-su-dung", icon: "guide", accentBg: "#EAE0FF" },
] as const;

export function PreschoolHeader() {
  const pathname = usePathname() || "/";
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 28);
    onScroll();
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [drawerOpen]);

  const isHomeRoute = pathname === "/" || pathname === "/trang-chu";

  const isItemActive = (href: string): boolean => {
    if (href === "/") return isHomeRoute;
    return pathname === href || pathname.startsWith(`${href}/`);
  };

  const handleNavClick = (event: React.MouseEvent<HTMLAnchorElement>, href: string) => {
    if (href === "/" && isHomeRoute && window.location.hash) {
      event.preventDefault();
      window.history.replaceState(null, "", "/");
      window.scrollTo({ top: 0, behavior: "smooth" });
    }
  };

  return (
    <header
      data-site-header
      className={`sticky top-0 z-50 transition-all duration-200 ${
        scrolled ? "py-1" : "py-1.5 sm:py-2"
      }`}
    >
      {/* Top Sunny Ribbon Bar (preserves email, hotline & VI/EN switcher from main TITKUL site) */}
      <div
        className={`hidden md:block overflow-hidden transition-all duration-200 ${
          scrolled ? "max-h-0 opacity-0" : "max-h-10 opacity-100"
        }`}
      >
        <div className="mx-auto max-w-7xl px-4 sm:px-6">
          <div className="mb-1.5 flex items-center justify-between rounded-full border-2 border-white/90 bg-[#fff8e5]/95 px-4 py-1 text-xs font-bold text-[#183b56] shadow-xs">
            <span className="inline-flex items-center gap-2">
              <span className="inline-block h-2.5 w-2.5 rounded-full bg-[#ff9b35]" aria-hidden="true" />
              Thế giới công nghệ thân thiện dành riêng cho Trường Mầm Non · Kết nối CSDL Giáo dục
            </span>
            <div className="flex items-center gap-4">
              <a href="mailto:kinhdoanh@titkul.com" className="hover:text-[#0b6cb8] transition">
                kinhdoanh@titkul.com
              </a>
              <a href="tel:0942429989" className="font-extrabold text-[#b85200] hover:text-[#d92d20] transition">
                Hotline: 094.242.9989
              </a>
              <a
                href="/tim-kiem"
                className="inline-flex items-center gap-1 rounded-full bg-white px-2.5 py-0.5 text-[11px] font-extrabold text-[#183b56] border border-[#cde8f8] hover:border-[#209cee]"
              >
                Tìm kiếm
              </a>
              <span className="inline-flex items-center gap-1 border-l border-[#e3cfa8] pl-3" aria-label="Chọn ngôn ngữ">
                <a href="/ngon-ngu?lang=vi" lang="vi" className="font-extrabold text-[#1267cc] hover:underline">
                  VI
                </a>
                <span aria-hidden="true">/</span>
                <a href="/ngon-ngu?lang=en" lang="en" className="text-[#4a6b84] hover:text-[#1267cc]">
                  EN
                </a>
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Main Cloud Gate Navigation Bar */}
      <div className="mx-auto max-w-7xl px-3 sm:px-6">
        <div
          className={`relative flex items-center justify-between gap-2 rounded-[30px] border-[3.5px] border-white bg-gradient-to-b from-white via-[#fffef9] to-[#eefaff] px-3.5 sm:px-5 shadow-[0_8px_0_rgba(58,165,219,0.28),0_14px_28px_rgba(24,59,86,0.14)] transition-all duration-200 ${
            scrolled ? "h-[64px]" : "h-[72px] sm:h-[78px]"
          }`}
        >
          {/* Official TITKUL Brand Logo + Colorful "Mầm non" Sticker Badge (Section 9.1) */}
          <a
            href={
              process.env.NEXT_PUBLIC_TITKUL_MAIN_URL ||
              (process.env.NODE_ENV === "production" ? "https://titkul.vn/" : "http://127.0.0.1:3001/")
            }
            aria-label="TITKUL, về trang chủ website chính"
            className="group flex items-center gap-2 sm:gap-2.5 shrink-0 focus-visible:outline-none rounded-2xl"
          >
            <img
              src="/assets/images/titkul/titkul-company-logo.png"
              alt="TITKUL"
              className="h-9 sm:h-11 w-auto max-w-[132px] sm:max-w-[144px] object-contain transition-transform duration-200 group-hover:scale-105"
            />
            <span className="inline-flex items-center gap-1 rounded-2xl border-2 border-white bg-gradient-to-r from-[#ffd83d] via-[#ffecb0] to-[#ffd83d] px-2.5 py-1 shadow-[0_3px_0_#d48b08]">
              <svg width="14" height="14" viewBox="0 0 20 20" fill="none" aria-hidden="true">
                <path d="M10 17Q11 6 18 4Q16 14 10 17Z" fill="#40B96C" />
                <path d="M10 17Q6 9 2 8Q4 15 10 17Z" fill="#8BD450" />
              </svg>
              <span className="pk-display text-xs sm:text-sm font-extrabold tracking-tight">
                <span className="text-[#d93b3b]">M</span>
                <span className="text-[#c96200]">ầ</span>
                <span className="text-[#1e8744]">m</span>{" "}
                <span className="text-[#1267cc]">n</span>
                <span className="text-[#8847c9]">o</span>
                <span className="text-[#d93b3b]">n</span>
              </span>
            </span>
          </a>

          {/* Desktop Illustrated Menu Pills */}
          <nav
            id="site-nav"
            aria-label="Điều hướng chính"
            className="hidden xl:flex items-center gap-1"
          >
            {NAV_ITEMS.map((item) => {
              const active = isItemActive(item.href);
              return (
                <a
                  key={item.href}
                  href={item.href}
                  onClick={(e) => handleNavClick(e, item.href)}
                  aria-current={active ? "page" : undefined}
                  style={active ? { backgroundColor: item.accentBg } : undefined}
                  className={`group relative inline-flex min-h-[44px] items-center gap-1.5 rounded-2xl px-3 py-1.5 text-[14px] font-extrabold transition-all ${
                    active
                      ? "border-2 border-white text-[#183b56] shadow-[0_4px_0_rgba(24,59,86,0.16)] -translate-y-0.5"
                      : "text-[#183b56] hover:bg-[#eef9ff] hover:-translate-y-0.5"
                  }`}
                >
                  <span className="shrink-0 transition-transform duration-200 group-hover:scale-110 group-hover:-rotate-6" aria-hidden="true">
                    {renderNavToyIcon(item.icon)}
                  </span>
                  <span>{item.label}</span>
                  {active && (
                    <span
                      aria-hidden="true"
                      className="pointer-events-none absolute -bottom-1 left-3 right-3 h-1.5 rounded-full bg-gradient-to-r from-[#ff9b35] via-[#ffd83d] to-[#ff81b5]"
                    />
                  )}
                </a>
              );
            })}
          </nav>

          {/* Desktop Toy CTA */}
          <div className="hidden lg:flex items-center gap-2 shrink-0">
            <PlayfulButton
              href="/lien-he"
              variant="candy-mango"
              size="sm"
              icon="phone"
            >
              Liên hệ tư vấn
            </PlayfulButton>
          </div>

          {/* Mobile Cartoon Hamburger Button (min 44x44px) */}
          <button
            type="button"
            aria-controls="pk-mobile-drawer"
            aria-expanded={drawerOpen}
            aria-label={drawerOpen ? "Đóng menu điều hướng" : "Mở menu điều hướng"}
            onClick={() => setDrawerOpen((v) => !v)}
            className="xl:hidden inline-flex h-12 w-12 items-center justify-center rounded-2xl border-[3px] border-white bg-gradient-to-b from-[#ffd83d] to-[#ff9b35] text-[#4a2100] shadow-[0_4px_0_#b85200] active:translate-y-0.5 cursor-pointer"
          >
            {drawerOpen ? (
              <svg width="22" height="22" viewBox="0 0 22 22" fill="none" aria-hidden="true">
                <path d="M5 5L17 17M17 5L5 17" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
              </svg>
            ) : (
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M4 7H20M4 12H20M4 17H20" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
              </svg>
            )}
          </button>
        </div>
      </div>

      {/* Mobile Storybook Drawer with Welcoming Bear Mascot (Section 9.1) */}
      {drawerOpen && (
        <div
          className="fixed inset-0 z-50 bg-[#183b56]/45 backdrop-blur-xs xl:hidden"
          onClick={(e) => {
            if (e.target === e.currentTarget) setDrawerOpen(false);
          }}
        >
          <div
            id="pk-mobile-drawer"
            role="dialog"
            aria-modal="true"
            aria-label="Menu điều hướng TITKUL Mầm non"
            className="ml-auto flex h-full w-full max-w-[350px] flex-col justify-between overflow-y-auto rounded-l-[34px] border-l-4 border-white bg-gradient-to-b from-[#eefbff] via-[#fffdf6] to-[#fff4d6] p-5 shadow-2xl"
          >
            <div className="space-y-4">
              <div className="flex items-center justify-between gap-2 border-b-2 border-dashed border-[#bfe6fb] pb-3">
                <div className="flex items-center gap-2">
                  <AnimatedMascot id="bear" size={56} />
                  <div>
                    <p className="pk-display text-base font-extrabold text-[#183b56]">
                      Xin chào Quý Thầy Cô!
                    </p>
                    <p className="text-xs font-bold text-[#4a6b84]">
                      Khám phá thế giới TITKUL Mầm non
                    </p>
                  </div>
                </div>
                <button
                  type="button"
                  aria-label="Đóng menu"
                  onClick={() => setDrawerOpen(false)}
                  className="inline-flex h-11 w-11 items-center justify-center rounded-full border-2 border-white bg-[#ff6868] text-white font-extrabold shadow-[0_3px_0_#b52828] cursor-pointer"
                >
                  ✕
                </button>
              </div>

              <nav aria-label="Điều hướng di động" className="grid gap-2">
                {NAV_ITEMS.map((item) => {
                  const active = isItemActive(item.href);
                  return (
                    <a
                      key={item.href}
                      href={item.href}
                      onClick={(e) => {
                        setDrawerOpen(false);
                        handleNavClick(e, item.href);
                      }}
                      style={{ backgroundColor: active ? item.accentBg : "#ffffff" }}
                      className={`flex min-h-[48px] items-center justify-between rounded-2xl border-2 px-4 py-2.5 text-base font-extrabold text-[#183b56] transition ${
                        active
                          ? "border-[#209cee] shadow-[0_4px_0_rgba(32,156,238,0.25)]"
                          : "border-[#dceefa] hover:border-[#65d5ff]"
                      }`}
                    >
                      <span className="inline-flex items-center gap-3">
                        {renderNavToyIcon(item.icon)}
                        <span>{item.label}</span>
                      </span>
                      <span className="text-[#209cee]" aria-hidden="true">→</span>
                    </a>
                  );
                })}
              </nav>
            </div>

            <div className="mt-6 space-y-3 border-t-2 border-dashed border-[#e8cfa3] pt-4">
              <PlayfulButton
                href="/lien-he"
                onClick={() => setDrawerOpen(false)}
                variant="candy-mango"
                icon="phone"
                className="w-full"
              >
                Liên hệ tư vấn ngay
              </PlayfulButton>
              <div className="flex items-center justify-between text-xs font-bold text-[#183b56] px-1">
                <a href="tel:0942429989" className="text-[#b85200]">
                  📞 094.242.9989
                </a>
                <a href="/tim-kiem" onClick={() => setDrawerOpen(false)} className="text-[#1267cc]">
                  🔍 Tìm kiếm
                </a>
                <span className="inline-flex gap-1.5">
                  <a href="/ngon-ngu?lang=vi" className="text-[#1267cc]">VI</a>
                  <span>/</span>
                  <a href="/ngon-ngu?lang=en">EN</a>
                </span>
              </div>
            </div>
          </div>
        </div>
      )}
    </header>
  );
}

function renderNavToyIcon(kind: NavItem["icon"]): React.ReactNode {
  switch (kind) {
    case "home":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M4 11L12 4L20 11V20H4V11Z" fill="#FFF3C4" stroke="#183B56" strokeWidth="2" strokeLinejoin="round" />
          <path d="M3 11.5L12 3.5L21 11.5" stroke="#FF6868" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round" />
          <rect x="10" y="14" width="4" height="6" rx="1.5" fill="#209CEE" />
        </svg>
      );
    case "product":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <rect x="4" y="8" width="16" height="12" rx="3" fill="#65D5FF" stroke="#183B56" strokeWidth="2" />
          <rect x="7" y="5" width="4" height="3" rx="1" fill="#FFD83D" stroke="#183B56" strokeWidth="1.6" />
          <rect x="13" y="5" width="4" height="3" rx="1" fill="#FF81B5" stroke="#183B56" strokeWidth="1.6" />
        </svg>
      );
    case "story":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <path d="M4 6L12 8V19L4 17V6Z" fill="#FFFDF5" stroke="#183B56" strokeWidth="2" strokeLinejoin="round" />
          <path d="M20 6L12 8V19L20 17V6Z" fill="#FFD83D" stroke="#183B56" strokeWidth="2" strokeLinejoin="round" />
        </svg>
      );
    case "news":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <rect x="4" y="4" width="16" height="16" rx="3.5" fill="#DCF8C6" stroke="#183B56" strokeWidth="2" />
          <line x1="8" y1="9" x2="16" y2="9" stroke="#183B56" strokeWidth="2" strokeLinecap="round" />
          <line x1="8" y1="13" x2="16" y2="13" stroke="#209CEE" strokeWidth="2" strokeLinecap="round" />
          <circle cx="17" cy="5" r="2.5" fill="#FF6868" />
        </svg>
      );
    case "video":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <rect x="3" y="6" width="14" height="12" rx="3" fill="#FF9B35" stroke="#183B56" strokeWidth="2" />
          <polygon points="17,10 21,7.5 21,16.5 17,14" fill="#FFD83D" stroke="#183B56" strokeWidth="1.8" strokeLinejoin="round" />
          <polygon points="8.5,9.5 13,12 8.5,14.5" fill="#FFFDF5" />
        </svg>
      );
    case "guide":
      return (
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none">
          <circle cx="9" cy="12" r="4.2" fill="#FFFDF5" stroke="#734BB0" strokeWidth="2.2" />
          <circle cx="15" cy="12" r="4.2" fill="#FFFDF5" stroke="#734BB0" strokeWidth="2.2" />
          <circle cx="9" cy="12" r="1.6" fill="#183B56" />
          <circle cx="15" cy="12" r="1.6" fill="#183B56" />
          <polygon points="12,16.5 10.5,14.5 13.5,14.5" fill="#FF9B35" />
        </svg>
      );
  }
}

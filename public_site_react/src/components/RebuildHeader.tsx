"use client";

import { useState } from "react";

const links = [
  ["Trang chủ", "/trang-chu"],
  ["Giới thiệu", "/trang-chu#ve-titkul"],
  ["Sản phẩm", "/san-pham"],
  ["Câu chuyện", "/case-study"],
  ["Tin tức", "/tin-tuc"],
  ["HDSD", "/huong-dan-su-dung"],
  ["Video", "/video"],
] as const;

export function RebuildHeader({ compact = false }: { compact?: boolean }) {
  const [open, setOpen] = useState(false);
  return (
    <header className={`site-header sticky top-0 z-50 bg-white/95 backdrop-blur-xl border-b border-tk-line${compact ? " site-header--compact" : ""}`} data-site-header>
      <div id="scrollBar" className="h-[2.5px] w-0 bg-gradient-to-r from-tk-blue via-sky-400 to-tk-red transition-all duration-75" aria-hidden="true" />
      <div className="site-header__top border-b border-slate-100 text-[11px] tracking-wider text-tk-muted">
        <div className="site-container site-header__top-inner max-w-7xl mx-auto px-6 h-8 flex items-center justify-between">
          <span className="flex items-center gap-2"><span className="inline-block h-1.5 w-1.5 rounded-full bg-tk-red" aria-hidden="true" />Phần mềm ứng dụng AI · Quản lý trường học thông minh &amp; Chuyển đổi số</span>
          <div className="site-header__top-contact flex items-center gap-5">
            <a href="mailto:kinhdoanh@titkul.com" className="hover:text-tk-blue transition">kinhdoanh@titkul.com</a>
            <a href="tel:0942429989" className="font-bold text-tk-navy hover:text-tk-red transition">Hotline: 094.242.9989</a>
            <span className="inline-flex items-center gap-1 border-l border-slate-200 pl-4" aria-label="Chọn ngôn ngữ">
              <a href="/ngon-ngu?lang=vi" lang="vi" aria-label="Chuyển sang tiếng Việt" className="hover:text-tk-blue transition">VI</a>
              <span aria-hidden="true">/</span>
              <a href="/ngon-ngu?lang=en" lang="en" aria-label="Switch to English" className="hover:text-tk-blue transition">EN</a>
            </span>
          </div>
        </div>
      </div>
      <div className="site-container site-header__main max-w-7xl mx-auto px-5 h-[72px] flex items-center justify-between gap-6">
        <a className="site-brand flex items-center shrink-0 group" href="/" aria-label="TITKUL, về trang Landing Page"><img src="/assets/images/titkul/titkul-company-logo.png" alt="TITKUL" className="h-11 w-[148px] object-cover transition-transform duration-300 group-hover:scale-105" /></a>
        <button className="site-menu-toggle tk-mobile-only lg:hidden flex flex-col justify-center items-center w-10 h-10 rounded-xl border border-tk-line bg-white cursor-pointer gap-1.5" type="button" aria-controls="site-nav" aria-expanded={open} aria-label={open ? "Đóng menu" : "Mở menu"} onClick={() => setOpen((value) => !value)}>
          <span className="w-5 h-0.5 bg-tk-navy" /><span className="w-5 h-0.5 bg-tk-navy" /><span className="w-5 h-0.5 bg-tk-navy" />
        </button>
        <nav className="site-nav tk-desktop-only hidden lg:flex items-center gap-7 text-[14px] font-semibold text-slate-600" id="site-nav" aria-label="Điều hướng chính">
          {links.map(([label, href]) => <a key={href} href={href} className="py-2 relative hover:text-tk-navy after:content-[''] after:absolute after:left-0 after:bottom-0 after:h-[2px] after:w-0 after:bg-tk-red after:transition-all after:duration-300 hover:after:w-full">{label}</a>)}
          <a className="site-nav__mobile-contact" href="/lien-he">Trao đổi với TITKUL <span aria-hidden="true">→</span></a>
        </nav>
        <a className="site-header__contact tk-desktop-only hidden lg:inline-flex group items-center gap-2 px-5 py-2.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white text-sm font-bold shadow-[0_8px_22px_rgba(18,103,204,0.22)] transition-all hover:-translate-y-0.5" href="/lien-he"><span className="site-header__contact-label">Liên hệ tư vấn</span><span aria-hidden="true" className="transition-transform group-hover:translate-x-0.5">→</span></a>
      </div>
      <div id="site-mobile-drawer" className={`site-mobile-drawer border-t border-tk-line bg-white px-5 py-4 shadow-xl lg:hidden${open ? " is-open" : ""}`}>
        <nav className="flex flex-col divide-y divide-slate-100 text-sm font-semibold text-tk-navy" aria-label="Điều hướng di động">
          {links.map(([label, href]) => <a key={href} href={href} onClick={() => setOpen(false)} className="py-3 flex justify-between">{label}<span className="text-tk-red" aria-hidden="true">→</span></a>)}
          <a href="/lien-he" onClick={() => setOpen(false)} className="mt-3 py-3 text-center rounded-full bg-tk-blue text-white">Liên hệ tư vấn ↗</a>
        </nav>
      </div>
    </header>
  );
}

"use client";

import { useState } from "react";

const links = [
  ["Trang chủ", "trang-chu"],
  ["Giới thiệu", "trang-chu#ve-titkul"],
  ["Sản phẩm", "san-pham"],
  ["Câu chuyện", "case-study"],
  ["Tin tức", "tin-tuc"],
  ["HDSD", "huong-dan-su-dung"],
  ["Video", "video"],
] as const;

export function LandingHeader() {
  const [open, setOpen] = useState(false);
  const close = () => setOpen(false);

  return (
    <header className="tk-home-header">
      <div className="tk-home-header__top">
        <div className="tk-home-header__top-inner">
          <span className="tk-home-header__top-note">Phần mềm ứng dụng AI · Quản lý trường học thông minh &amp; Chuyển đổi số</span>
          <div className="tk-home-header__top-contact">
            <a href="mailto:kinhdoanh@titkul.com">kinhdoanh@titkul.com</a>
            <a href="tel:0942429989">Hotline: 094.242.9989</a>
            <span className="inline-flex items-center gap-1" aria-label="Chọn ngôn ngữ">
              <a href="/ngon-ngu?lang=vi" lang="vi" aria-label="Chuyển sang tiếng Việt">VI</a>
              <span aria-hidden="true">/</span>
              <a href="/ngon-ngu?lang=en" lang="en" aria-label="Switch to English">EN</a>
            </span>
          </div>
        </div>
      </div>
      <div className="tk-home-header__inner">
        <a className="tk-home-logo" href="/" aria-label="TITKUL, về đầu trang">
          <img src="/assets/images/titkul/titkul-company-logo.png" alt="TITKUL - Giải pháp chuyển đổi số thông minh" />
        </a>
        <button
          className="tk-home-menu-toggle"
          type="button"
          aria-controls="tk-home-nav"
          aria-expanded={open}
          aria-label={open ? "Đóng menu điều hướng" : "Mở menu điều hướng"}
          onClick={() => setOpen((value) => !value)}
        >
          <span /><span /><span />
        </button>
        <nav className={`tk-home-nav${open ? " is-open" : ""}`} id="tk-home-nav" aria-label="Điều hướng chính" aria-hidden={!open}>
          {links.map(([label, href]) => <a key={href} href={`/${href}`} onClick={close}>{label}</a>)}
          <a className="tk-home-header-cta tk-home-nav__mobile-cta" href="/lien-he" onClick={close}>Liên hệ tư vấn <span className="tk-home-cta-arrow" aria-hidden="true">→</span></a>
        </nav>
        <a className="tk-home-header-cta" href="/lien-he" aria-label="Liên hệ tư vấn với TITKUL">Liên hệ tư vấn <span className="tk-home-cta-arrow" aria-hidden="true">→</span></a>
      </div>
    </header>
  );
}

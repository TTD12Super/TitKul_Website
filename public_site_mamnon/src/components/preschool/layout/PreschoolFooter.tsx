"use client";

import React, { useState } from "react";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";

export function PreschoolFooter({ embeddedInContactScene = false }: { embeddedInContactScene?: boolean }) {
  const [balloonLaunching, setBalloonLaunching] = useState(false);

  const handleBackToSky = () => {
    setBalloonLaunching(true);
    window.scrollTo({ top: 0, behavior: "smooth" });
    window.setTimeout(() => setBalloonLaunching(false), 1100);
  };

  const footerBody = (
    <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-12 pb-10">
      {/* Top Farewell Banner with Waving Kitten & Hot-Air Balloon Back-to-Top */}
      <div className="pk-wood-frame mb-10">
        <div className="pk-wood-frame__paper flex flex-col md:flex-row items-center justify-between gap-6 p-6 sm:p-8">
          <div className="flex flex-col sm:flex-row items-center gap-4 text-center sm:text-left">
            <AnimatedMascot id="cat" size={92} label="Mèo vàng vẫy tay tạm biệt" />
            <div className="space-y-1.5">
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#ffe89e] px-3 py-1 text-xs font-extrabold text-[#5e371e]">
                ✨ Cùng TITKUL xây dựng ngôi trường mầm non hạnh phúc
              </span>
              <h2 className="pk-display text-2xl sm:text-3xl font-extrabold text-[#183b56]">
                Đội ngũ TITKUL luôn sẵn sàng lắng nghe nhà trường!
              </h2>
              <p className="text-sm sm:text-base font-semibold text-[#2e5370] max-w-xl">
                Đặt lịch khảo sát trực tiếp, trải nghiệm demo Website &amp; Zalo MiniApp hoặc đăng ký buổi tập huấn cho giáo viên tại đơn vị.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center justify-center gap-3 shrink-0">
            <PlayfulButton href="/lien-he" variant="candy-mango" icon="phone">
              Trao đổi với TITKUL
            </PlayfulButton>
            <PlayfulButton
              onClick={handleBackToSky}
              variant="cloud"
              icon="hot-air-balloon"
              ariaLabel="Bay khinh khí cầu lên lại bầu trời đầu trang"
              className={balloonLaunching ? "-translate-y-4 transition-transform duration-700" : ""}
            >
              Bay lên bầu trời ↑
            </PlayfulButton>
          </div>
        </div>
      </div>

      {/* Main 4-Column Information Cards on High-Contrast Warm Cream */}
      <div className="pk-crystal-card p-5 sm:p-8">
        <div className="grid items-start gap-4 sm:grid-cols-2 lg:grid-cols-12">
          {/* Column 1: Official Brand & Office Info */}
          <section className="lg:col-span-3 h-full min-w-0 space-y-3 rounded-2xl border border-[#ebd5a9] bg-[#fffdf6] p-4">
            <a
              href="/"
              aria-label="TITKUL Mầm non, về trang chủ"
              className="inline-flex items-center gap-2.5"
            >
              <img
                src="/assets/images/titkul/titkul-company-logo.png"
                alt="TITKUL"
                className="h-11 w-auto max-w-[146px] object-contain"
              />
              <span className="rounded-xl border-2 border-[#ffd83d] bg-[#fff4c2] px-2.5 py-0.5 pk-display text-xs font-extrabold text-[#7d491b]">
                Mầm non
              </span>
            </a>
            <div className="rounded-2xl border-2 border-[#f2d9a6] bg-[#fff8e5] p-3.5 text-xs font-bold text-[#183b56] space-y-1">
              <span className="block text-[11px] font-extrabold uppercase tracking-wider text-[#b85200]">
                🏫 Văn phòng trụ sở
              </span>
              <p>572/14B Âu Cơ, Phường Bảy Hiền, Tp.HCM</p>
            </div>
          </section>

          {/* Column 2: Preschool & School Ecosystem Products */}
          <nav aria-label="Danh mục sản phẩm" className="lg:col-span-3 h-full min-w-0 space-y-3 rounded-2xl border border-[#ebd5a9] bg-[#fffdf6] p-4">
            <h3 className="pk-display text-lg font-extrabold text-[#183b56] flex items-center gap-2">
              Sản phẩm Mầm non
            </h3>
            <ul className="space-y-2 text-sm font-bold text-[#2e5370]">
              <li>
                <a href="/san-pham?detail=website" className="hover:text-[#1267cc] transition inline-flex items-center gap-1.5">
                  <span>▸</span> Website Quản Lý Trường Học
                </a>
              </li>
              <li>
                <a href="/san-pham?detail=miniapp" className="hover:text-[#1267cc] transition inline-flex items-center gap-1.5">
                  <span>▸</span> TITKUL Zalo MiniApp
                </a>
              </li>
              <li>
                <a href="/san-pham?detail=h2school" className="hover:text-[#1267cc] transition inline-flex items-center gap-1.5">
                  <span>▸</span> Ứng dụng H2School (Mầm non)
                </a>
              </li>
              <li>
                <a href="/san-pham" className="hover:text-[#1267cc] transition inline-flex items-center gap-1.5">
                  <span>▸</span> Tất cả giải pháp TITKUL
                </a>
              </li>
            </ul>
          </nav>

          {/* Column 3: Quick Discovery & Policies */}
          <nav aria-label="Liên kết nhanh" className="lg:col-span-3 h-full min-w-0 space-y-3 rounded-2xl border border-[#ebd5a9] bg-[#fffdf6] p-4">
            <h3 className="pk-display text-lg font-extrabold text-[#183b56] flex items-center gap-2">
              Khám phá
            </h3>
            <ul className="space-y-2 text-sm font-bold text-[#2e5370]">
              <li><a href="/#gioi-thieu-titkul" className="hover:text-[#1267cc] transition">Giới thiệu TITKUL</a></li>
              <li><a href="/case-study" className="hover:text-[#1267cc] transition">Câu chuyện triển khai</a></li>
              <li><a href="/tin-tuc" className="hover:text-[#1267cc] transition">Bảng tin mầm non</a></li>
              <li><a href="/video" className="hover:text-[#1267cc] transition">Rạp phim video</a></li>
              <li><a href="/huong-dan-su-dung" className="hover:text-[#1267cc] transition">Thư viện HDSD</a></li>
              <li><a href="/van-ban-phap-ly" className="hover:text-[#1267cc] transition">Văn bản pháp lý</a></li>
            </ul>
          </nav>

          {/* Column 4: Direct Contact & Registration Forms */}
          <section className="lg:col-span-3 h-full min-w-0 space-y-3 rounded-2xl border border-[#ebd5a9] bg-[#fffdf6] p-4">
            <h3 className="pk-display text-lg font-extrabold text-[#183b56] flex items-center gap-2">
              Kết nối &amp; Hỗ trợ
            </h3>
            <div className="space-y-2 text-sm font-bold text-[#183b56]">
              <a href="tel:02877787972" className="block rounded-xl bg-[#fff8e5] border border-[#edd6a8] px-3 py-2 hover:border-[#209cee]">
                ☎️ Điện thoại: (028) 7778.7972
              </a>
              <a href="tel:0942429989" className="block rounded-xl bg-[#fff0d4] border border-[#f5c26b] px-3 py-2 text-[#9c4200] hover:border-[#e06d06]">
                📱 Hotline: 094.242.9989
              </a>
              <a href="mailto:kinhdoanh@titkul.com" className="block break-words rounded-xl bg-[#eef9ff] border border-[#bce4fb] px-3 py-2 text-[#0b6cb8] hover:border-[#209cee]">
                ✉️ kinhdoanh@titkul.com
              </a>
            </div>
            <div className="flex flex-wrap gap-2 pt-1 text-xs font-extrabold">
              <a href="/phieu-dang-ky" className="rounded-full bg-[#e6f7ff] px-3 py-1.5 text-[#0b6cb8] hover:bg-[#cdeeff]">
                Phiếu đăng ký dịch vụ ↗
              </a>
            </div>
          </section>
        </div>

        {/* Bottom Copyright & Crystal Sparkle Strip */}
        <div className="mt-6 border-t border-[#ebd5a9] pt-4 text-center text-xs font-bold text-[#4a6b84]">
          <span>
            © {new Date().getFullYear()} Công ty Cổ phần TITKUL. All rights reserved.
          </span>
        </div>
      </div>
    </div>
  );

  if (embeddedInContactScene) {
    return <footer className="relative z-10">{footerBody}</footer>;
  }

  return (
    <footer className="relative">
      <SceneSection bgKey="bg07_underground_footer" ariaLabel="Chân trang TITKUL Mầm non">
        {footerBody}
      </SceneSection>
    </footer>
  );
}

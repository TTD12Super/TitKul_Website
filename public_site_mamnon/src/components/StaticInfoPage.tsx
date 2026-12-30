import React from "react";
import { SafeImage } from "./SafeImage";
import { OFFICIAL_TITKUL_INTRO_PARAGRAPHS } from "./CompanyStoryHomeSection";
import { cleanProductText } from "@/lib/productCatalog";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

export type StaticPageItem = {
  title?: string;
  summary?: string;
  body?: string;
  photo?: string;
  type: string;
};

function imagePath(path?: string) {
  if (!path || path === "f1-9377.jpg") {
    return "/assets/images/titkul/practical/school-training.png";
  }
  if (/^(https?:)?\/\//i.test(path) || path.startsWith("/")) return path;
  return `/upload/news/${path.split("/").map(encodeURIComponent).join("/")}`;
}

function textBlocks(value?: string) {
  const source = (value ?? "")
    .replace(/<\s*br\s*\/?\s*>/gi, "\n")
    .replace(/<\s*\/(?:p|div|li|h[1-6]|section)\s*>/gi, "\n")
    .replace(/<\s*(?:p|div|li|h[1-6]|section)\b[^>]*>/gi, "\n")
    .replace(/<[^>]*>/g, " ");
  return source.split(/\n+/).map(cleanProductText).filter(Boolean);
}

export function StaticInfoPage({ item }: { item: StaticPageItem }) {
  const isLegal = item.type === "van-ban-phap-ly";
  const title =
    cleanProductText(item.title) ||
    (isLegal ? "Văn bản & thông tin pháp lý" : "Giới thiệu Công ty Cổ Phần Titkul");
  const intro = cleanProductText(item.summary) || OFFICIAL_TITKUL_INTRO_PARAGRAPHS[0];
  const rawBody = textBlocks(item.body);
  const body =
    rawBody.length > 0
      ? rawBody.filter((p, idx) => !(idx === 0 && p === intro))
      : isLegal
      ? []
      : [...OFFICIAL_TITKUL_INTRO_PARAGRAPHS.slice(1)];

  return (
    <div className="pk-world min-h-screen">
      <SceneSection bgKey="bg02_sky_about" className="pb-16">
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-8">
          <div className="grid gap-8 lg:grid-cols-12 items-center">
            <div className="lg:col-span-7 pk-cloud-card p-6 sm:p-9 space-y-4">
              <div className="flex items-center justify-between gap-2">
                <span className="rounded-full bg-[#e3f7ff] px-3.5 py-1 text-xs font-extrabold text-[#0b6cb8]">
                  🏫 Công ty Cổ Phần TITKUL · Thành lập năm 2020
                </span>
                <AnimatedMascot id={isLegal ? "owl" : "bear"} size={76} />
              </div>
              <h1 className="pk-sticker-title pk-h1-hero">
                {isLegal ? (
                  <>
                    Văn bản &amp; thông tin <span className="text-[#1267cc]">pháp lý</span>
                  </>
                ) : (
                  <>
                    Ngôi trường số <span className="text-[#1267cc]">thông minh</span> &amp;{" "}
                    <span className="text-[#e06d06]">yêu thương</span>
                  </>
                )}
              </h1>
              <p className="pk-body-lead font-semibold text-[#2e5370]">{intro}</p>
              <div className="flex flex-wrap gap-3 pt-1">
                <PlayfulButton href="#about-timeline" variant="wood" icon="wood-explore">
                  Hành trình phát triển ↓
                </PlayfulButton>
                {!isLegal && (
                  <PlayfulButton href="/van-ban-phap-ly" variant="cloud" icon="book">
                    Văn bản pháp lý
                  </PlayfulButton>
                )}
              </div>
            </div>

            <div className="lg:col-span-5">
              <div className="pk-sticker-card p-3.5 -rotate-1">
                <span aria-hidden="true" className="pk-washi-tape bg-gradient-to-r from-[#65d5ff] to-[#9be4ff]" />
                <SafeImage
                  src={imagePath(item.photo)}
                  alt={title}
                  fallbackSrc="/assets/images/titkul/practical/titkul-solutions-booth.png"
                  className="h-64 sm:h-72 w-full rounded-2xl object-cover"
                />
                <p className="mt-2.5 text-center text-xs sm:text-sm font-extrabold text-[#183b56]">
                  🌟 Đồng hành chuyển đổi số cùng ngành Giáo dục từ năm 2020
                </p>
              </div>
            </div>
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="clouds-to-meadow" />

      <SceneSection bgKey="bg04_ground_benefits" className="py-16 sm:py-24">
        <main data-view="static" className="mx-auto max-w-7xl px-4 sm:px-6 space-y-12">
          {/* 4 Verified Company Facts */}
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {[
              ["Năm thành lập", "2020", "TP. Hồ Chí Minh, Việt Nam"],
              ["Lĩnh vực cốt lõi", "Phần mềm ứng dụng AI", "Cơ quan, ban ngành · Giáo dục · Doanh nghiệp"],
              ["Trụ sở chính", "572/14B Âu Cơ", "Phường Bảy Hiền, TP. Hồ Chí Minh"],
              ["Liên hệ chính thức", "(028) 7778.7972", "kinhdoanh@titkul.com · 094.242.9989"],
            ].map(([eyebrow, val, det]) => (
              <article key={eyebrow} className="pk-sticker-card p-5 space-y-1.5">
                <span className="text-xs font-extrabold uppercase text-[#b85200]">{eyebrow}</span>
                <p className="pk-display text-xl font-extrabold text-[#183b56]">{val}</p>
                <p className="text-xs font-semibold text-[#2e5370]">{det}</p>
              </article>
            ))}
          </div>

          {body.length > 0 && (
            <div className="pk-wood-frame">
              <div className="pk-wood-frame__paper p-6 sm:p-9 space-y-4">
                <h2 className="pk-display text-2xl sm:text-3xl font-extrabold text-[#183b56]">
                  {title}
                </h2>
                {body.map((p, idx) => (
                  <p key={idx} className="text-sm sm:text-base font-semibold leading-relaxed text-[#2e5370]">
                    {p}
                  </p>
                ))}
              </div>
            </div>
          )}

          {/* Milestones & 4 Core Pillars */}
          <section id="about-timeline" className="space-y-8">
            <h2 className="pk-sticker-title pk-h2-sec text-center">
              Chặng đường phát triển <span className="text-[#1267cc]">TITKUL</span>
            </h2>
            <div className="grid gap-6 md:grid-cols-3">
              {[
                [
                  "2020",
                  "Thành lập Công ty Cổ Phần Titkul",
                  "Chuyên về nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo, đáp ứng nhu cầu chuyển đổi số cho cơ quan, ban ngành và ngành Giáo dục.",
                ],
                [
                  "Giáo dục",
                  "Quản lý trường học thông minh Mầm Non – THPT",
                  "Phát triển phần mềm/ứng dụng thông minh, tự động từ Mầm Non, Tiểu học đến THPT, kết nối cơ sở dữ liệu dùng chung của Sở GD & ĐT Tp.HCM.",
                ],
                [
                  "Hệ sinh thái",
                  "Liên kết đối tác chiến lược",
                  "Xây dựng hệ sinh thái với nhiều đối tác chiến lược cung cấp đa dạng phân hệ học tập và giảng dạy tăng cường.",
                ],
              ].map(([badge, heading, desc]) => (
                <article key={heading} className="pk-storybook-card p-6 space-y-3">
                  <span className="inline-block rounded-full bg-[#ffe89e] px-3.5 py-1 text-xs font-extrabold text-[#7d491b]">
                    {badge}
                  </span>
                  <h3 className="pk-display text-xl font-extrabold text-[#183b56]">{heading}</h3>
                  <p className="text-sm font-semibold leading-relaxed text-[#2e5370]">{desc}</p>
                </article>
              ))}
            </div>
          </section>
        </main>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />
      <PreschoolFooter />
    </div>
  );
}

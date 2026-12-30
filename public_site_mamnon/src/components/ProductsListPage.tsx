import React from "react";
import type { PublicProduct } from "@/lib/publicApi";
import { buildProductCards } from "@/lib/productCatalog";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";
import {
  StorybookLaptopMockup,
  StorybookPhoneMockup,
} from "@/components/preschool/product/DeviceMockups";

const PRESCHOOL_PRIORITY_ORDER: Record<string, number> = {
  website: 0,
  miniapp: 1,
  h2school: 2,
};

export function ProductsListPage({ products }: { products: PublicProduct[] }) {
  // Prioritize kindergarten products (Website Mầm non -> Zalo MiniApp -> H2School)
  const cards = buildProductCards(products).sort(
    (a, b) => (PRESCHOOL_PRIORITY_ORDER[a.key] ?? 9) - (PRESCHOOL_PRIORITY_ORDER[b.key] ?? 9)
  );

  return (
    <div className="pk-world min-h-screen">
      {/* Hero Banner in Sky-to-Meadow Garden */}
      <SceneSection bgKey="bg01_sky_hero" className="pb-14">
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-8">
          <div className="pk-cloud-card mx-auto max-w-4xl p-6 sm:p-10 text-center space-y-4">
            <div className="flex justify-center gap-3">
              <AnimatedMascot id="bear" size={82} />
              <AnimatedMascot id="rabbit" size={84} />
            </div>
            <span className="inline-block rounded-full bg-[#e3f7ff] border-2 border-[#65d5ff] px-4 py-1 text-xs font-extrabold text-[#0b6cb8]">
              🌿 Khu vườn công nghệ TITKUL Mầm non
            </span>
            <h1 className="pk-sticker-title pk-h1-hero">
              Hệ sinh thái <span className="text-[#1267cc]">giải pháp số</span>{" "}
              <span className="text-[#e06d06]">trường mầm non</span>
            </h1>
            <p className="pk-body-lead mx-auto max-w-2xl font-semibold text-[#2e5370]">
              Kết nối đồng bộ giữa Ban Giám Hiệu, cô giáo, bếp bán trú và phụ huynh trên các nền tảng trực quan, thân thiện và không rườm rà thao tác.
            </p>
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="clouds-to-meadow" />

      {/* Product Houses Grid in Meadow Background */}
      <SceneSection bgKey="bg03_ground_products" className="py-16 sm:py-24">
        <main data-view="products" className="mx-auto max-w-7xl px-4 sm:px-6 space-y-10">
          <div className="grid gap-8 lg:grid-cols-2 data-content" aria-label="Danh sách sản phẩm">
            {cards.map((item, idx) => {
              const isPreschoolCore = item.key === "website" || item.key === "miniapp" || item.key === "h2school";
              const detailHref =
                item.key === "website"
                  ? "/san-pham?detail=website"
                  : item.key === "miniapp"
                  ? "/san-pham?detail=miniapp"
                  : item.key === "h2school"
                  ? "/san-pham?detail=h2school"
                  : item.href;

              return (
                <article
                  key={item.key}
                  className="pk-sticker-card flex flex-col justify-between p-6 sm:p-8"
                >
                  <div className="space-y-5">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span
                        className={`rounded-full px-3.5 py-1 text-xs font-extrabold ${
                          isPreschoolCore
                            ? "bg-[#ffe89e] text-[#7d491b]"
                            : "bg-[#e6f7ff] text-[#0b6cb8]"
                        }`}
                      >
                        {String(idx + 1).padStart(2, "0")} · {item.badge}
                        {isPreschoolCore ? " · Ưu tiên Mầm non" : ""}
                      </span>
                      <AnimatedMascot
                        id={
                          item.key === "website"
                            ? "bear"
                            : item.key === "miniapp"
                            ? "rabbit"
                            : item.key === "h2school"
                            ? "giraffe"
                            : "owl"
                        }
                        size={62}
                      />
                    </div>

                    {/* Visual Device Showcase */}
                    <div className="rounded-3xl border-2 border-dashed border-[#d9e9b9] bg-[#f8fdf0] p-4 flex items-center justify-center min-h-[250px]">
                      {item.key === "website" ? (
                        <StorybookLaptopMockup
                          src={item.images[0]}
                          alt={item.title}
                          caption={item.title}
                        />
                      ) : (
                        <div className="flex items-center justify-center gap-4">
                          {item.images.slice(0, 2).map((img, i) => (
                            <StorybookPhoneMockup
                              key={img}
                              src={img}
                              alt={`${item.title} ${i + 1}`}
                              badge={i === 0 ? item.badge : undefined}
                              className={i === 1 ? "hidden sm:inline-block rotate-2" : "-rotate-2"}
                            />
                          ))}
                        </div>
                      )}
                    </div>

                    <div>
                      <h2 className="pk-display pk-h3-card font-extrabold text-[#183b56]">
                        {item.title}
                      </h2>
                      <p className="mt-2 text-sm sm:text-base font-semibold leading-relaxed text-[#2e5370]">
                        {item.description}
                      </p>
                    </div>
                  </div>

                  <div className="mt-6 flex flex-wrap items-center justify-between gap-3 border-t-2 border-dashed border-[#e5dec9] pt-5">
                    <PlayfulButton
                      href={detailHref}
                      variant={
                        item.key === "website"
                          ? "candy-ocean"
                          : item.key === "miniapp"
                          ? "candy-mango"
                          : "candy-green"
                      }
                      icon="paw"
                    >
                      Xem chi tiết sản phẩm
                    </PlayfulButton>
                    <a
                      href="/lien-he"
                      className="text-xs sm:text-sm font-extrabold text-[#0b6cb8] hover:underline"
                    >
                      Đăng ký xem demo →
                    </a>
                  </div>
                </article>
              );
            })}
          </div>
        </main>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />
      <PreschoolFooter />
    </div>
  );
}

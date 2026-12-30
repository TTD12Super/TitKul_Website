import React from "react";
import { PUBLIC_PRODUCT_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicProduct } from "@/lib/publicApi";
import { cleanProductText, productKeyFor, productPresets } from "@/lib/productCatalog";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

export function SearchResultsPage({
  query,
  items,
  total,
  page,
}: {
  query: string;
  items: PublicProduct[];
  total: number;
  page: number;
}) {
  const pageCount = Math.ceil(total / 20);

  return (
    <div className="pk-world min-h-screen">
      <SceneSection bgKey="bg01_sky_hero" className="pb-14">
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-8">
          <div className="pk-cloud-card mx-auto max-w-3xl p-6 sm:p-9 space-y-4">
            <div className="flex items-center gap-3">
              <AnimatedMascot id="owl" size={78} />
              <div>
                <span className="rounded-full bg-[#e3f7ff] px-3 py-1 text-xs font-extrabold text-[#0b6cb8]">
                  🔍 Kính lúp Cú Mèo · Tìm kiếm giải pháp
                </span>
                <h1 className="pk-display mt-1 text-3xl sm:text-4xl font-extrabold text-[#183b56]">
                  Tìm kiếm trong thế giới TITKUL
                </h1>
              </div>
            </div>

            <form action="/tim-kiem" method="get" className="flex flex-col sm:flex-row gap-3">
              <input
                name="keyword"
                defaultValue={query}
                maxLength={120}
                placeholder="Nhập tên giải pháp (VD: MiniApp, H2School, Website...)"
                aria-label="Từ khóa tìm kiếm"
                className="pk-input flex-1"
              />
              <PlayfulButton type="submit" variant="candy-ocean" icon="sparkle">
                Tìm ngay
              </PlayfulButton>
            </form>

            <p className="text-sm font-bold text-[#2e5370]">
              {query
                ? `Tìm thấy ${total} kết quả cho từ khóa “${query}”`
                : "Nhập từ khóa phía trên để tra cứu nhanh sản phẩm & giải pháp TITKUL."}
            </p>
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="clouds-to-meadow" />

      <SceneSection bgKey="bg03_ground_products" className="py-16">
        <main data-view="search" className="mx-auto max-w-7xl px-4 sm:px-6 space-y-10">
          {items.length > 0 ? (
            <section className="grid gap-7 sm:grid-cols-2 lg:grid-cols-3" aria-label="Kết quả tìm kiếm">
              {items.map((item) => {
                const key = productKeyFor(`${item.title} ${item.slug_vi}`);
                const preset = productPresets.find((c) => c.key === key);
                const image =
                  preset?.images[0] ??
                  (item.photo
                    ? /^(https?:)?\/\//i.test(item.photo) || item.photo.startsWith("/")
                      ? item.photo
                      : `/upload/product/${item.photo.split("/").map(encodeURIComponent).join("/")}`
                    : PUBLIC_PRODUCT_IMAGE_FALLBACK);
                const href = key ? `/san-pham?detail=${key}` : item.slug_vi ? `/${item.slug_vi}` : "/san-pham";
                return (
                  <article key={item.id} className="pk-sticker-card flex flex-col justify-between p-5">
                    <div>
                      <a
                        href={href}
                        className="mb-4 flex h-44 items-center justify-center overflow-hidden rounded-2xl bg-[#fff8e5] p-3"
                      >
                        <SafeImage
                          src={image}
                          fallbackSrc={PUBLIC_PRODUCT_IMAGE_FALLBACK}
                          alt={item.title}
                          className="h-full w-full object-contain"
                          loading="lazy"
                        />
                      </a>
                      <span className="text-xs font-extrabold uppercase text-[#b85200]">
                        {preset?.badge ?? "Giải pháp TITKUL"}
                      </span>
                      <h2 className="pk-display mt-1 text-xl font-extrabold text-[#183b56]">
                        <a href={href} className="hover:text-[#0b6cb8]">
                          {item.title}
                        </a>
                      </h2>
                      <p className="mt-2 text-sm font-semibold text-[#2e5370]">
                        {cleanProductText(item.summary)}
                      </p>
                    </div>
                    <div className="mt-5 pt-3 border-t border-dashed border-[#e5dec9]">
                      <PlayfulButton href={href} variant="candy-green" size="sm" icon="paw">
                        Xem chi tiết
                      </PlayfulButton>
                    </div>
                  </article>
                );
              })}
            </section>
          ) : (
            <div className="pk-cloud-card mx-auto max-w-xl p-8 text-center space-y-4">
              <AnimatedMascot id="rabbit" size={88} />
              <h2 className="pk-display text-2xl font-extrabold text-[#183b56]">
                {query ? `Chưa tìm thấy kết quả cho “${query}”` : "Khám phá các sản phẩm mầm non tiêu biểu"}
              </h2>
              <div className="flex flex-wrap justify-center gap-3">
                <PlayfulButton href="/san-pham?detail=website" variant="candy-ocean" size="sm" icon="paw">
                  Website Mầm non
                </PlayfulButton>
                <PlayfulButton href="/san-pham?detail=miniapp" variant="candy-mango" size="sm" icon="paw">
                  Zalo MiniApp
                </PlayfulButton>
              </div>
            </div>
          )}

          {pageCount > 1 && (
            <nav aria-label="Phân trang" className="flex justify-center gap-2">
              {Array.from({ length: pageCount }, (_, i) => i + 1).map((n) =>
                n === page ? (
                  <span
                    key={n}
                    aria-current="page"
                    className="grid h-11 w-11 place-items-center rounded-2xl border-2 border-white bg-[#ffd83d] font-extrabold text-[#183b56]"
                  >
                    {n}
                  </span>
                ) : (
                  <a
                    key={n}
                    href={`/tim-kiem?keyword=${encodeURIComponent(query)}&p=${n}`}
                    className="grid h-11 w-11 place-items-center rounded-2xl border-2 border-white bg-white font-extrabold text-[#183b56]"
                  >
                    {n}
                  </a>
                )
              )}
            </nav>
          )}
        </main>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />
      <PreschoolFooter />
    </div>
  );
}

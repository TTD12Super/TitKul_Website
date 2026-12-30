import React from "react";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

/**
 * Section 12.1 — Custom 404 Page: "Mascot đi lạc"
 */
export default function NotFoundPage() {
  return (
    <div className="pk-world min-h-screen">
      <SceneSection bgKey="bg05_ground_stories" className="pb-20">
        <PreschoolHeader />
        <main data-view="not-found" className="mx-auto max-w-3xl px-4 sm:px-6 pt-12">
          <div className="pk-cloud-card p-8 sm:p-12 text-center space-y-5">
            <div className="flex items-center justify-center gap-4">
              <AnimatedMascot id="bear" size={102} label="Gấu nhỏ đi lạc" />
              <AnimatedMascot id="owl" size={94} label="Cú mèo soi bản đồ" />
            </div>
            <span className="inline-block rounded-full bg-[#ffe89e] px-4 py-1 text-xs font-extrabold text-[#7d491b]">
              🧭 Ôi! Lối mòn 404 trong khu rừng cổ tích
            </span>
            <h1 className="pk-sticker-title pk-h1-hero">
              Gấu nhỏ đi lạc <span className="text-[#e06d06]">mất rồi!</span>
            </h1>
            <p className="pk-body-lead mx-auto max-w-xl font-semibold text-[#2e5370]">
              Trang bạn đang tìm không có ở khúc rừng này. Hãy để Cú Mèo dẫn bạn quay về bầu trời trang chủ hoặc khu vườn sản phẩm nhé!
            </p>
            <div className="flex flex-wrap justify-center gap-3.5 pt-2">
              <PlayfulButton href="/" variant="candy-mango" size="lg" icon="crayon-back">
                Về trang chủ TITKUL Mầm non
              </PlayfulButton>
              <PlayfulButton href="/san-pham" variant="wood" size="lg" icon="wood-explore">
                Vào khu vườn sản phẩm
              </PlayfulButton>
            </div>
          </div>
        </main>
      </SceneSection>
      <SceneTransition variant="forest-to-underground" />
      <PreschoolFooter />
    </div>
  );
}

import React from "react";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

export function PublicCartPage() {
  return (
    <div className="pk-world min-h-screen">
      <SceneSection bgKey="bg03_ground_products" className="pb-20">
        <PreschoolHeader />
        <main data-view="cart" className="mx-auto max-w-3xl px-4 sm:px-6 pt-12">
          <div className="pk-cloud-card p-8 sm:p-12 text-center space-y-4">
            <AnimatedMascot id="bear" size={104} />
            <h1 className="pk-display text-2xl sm:text-3xl font-extrabold text-[#183b56]">
              Giỏ giải pháp hiện đang trống
            </h1>
            <p className="text-sm sm:text-base font-semibold text-[#2e5370]">
              Các giải pháp trường mầm non TITKUL được tư vấn và cấu hình riêng theo quy mô từng trường. Hãy khám phá sản phẩm hoặc đăng ký trải nghiệm demo trực tiếp!
            </p>
            <div className="flex flex-wrap justify-center gap-3 pt-2">
              <PlayfulButton href="/san-pham" variant="wood" icon="wood-explore">
                Khám phá sản phẩm
              </PlayfulButton>
              <PlayfulButton href="/lien-he" variant="candy-mango" icon="phone">
                Liên hệ tư vấn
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

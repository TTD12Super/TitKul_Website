"use client";

import React from "react";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PreschoolContactMailboxForm } from "@/components/preschool/sections/PreschoolContactMailboxForm";

export function ContactPage() {
  return (
    <div className="pk-world min-h-screen">
      <SceneSection bgKey="bg01_sky_hero" className="pb-14">
        <PreschoolHeader />
        <div className="mx-auto max-w-7xl px-4 sm:px-6 pt-8">
          <div className="pk-cloud-card mx-auto max-w-4xl p-6 sm:p-9 text-center space-y-3">
            <div className="flex justify-center gap-3">
              <AnimatedMascot id="elephant" size={88} />
              <AnimatedMascot id="bird" size={68} />
            </div>
            <span className="inline-block rounded-full bg-[#ffe89e] px-4 py-1 text-xs font-extrabold text-[#7d491b]">
              📮 Hòm thư vui vẻ · Kết nối cùng đội ngũ TITKUL Mầm non
            </span>
            <h1 className="pk-sticker-title pk-h1-hero">
              Mọi kết nối đẹp bắt đầu từ{" "}
              <span className="text-[#e06d06]">một lời nhắn</span>
            </h1>
            <p className="pk-body-lead mx-auto max-w-2xl font-semibold text-[#2e5370]">
              Để lại thông tin của Quý Nhà trường hoặc Quý Phụ huynh — đội ngũ TITKUL sẽ chủ động liên hệ tư vấn và sắp xếp buổi giới thiệu phù hợp.
            </p>
          </div>
        </div>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />

      <SceneSection bgKey="bg07_underground_footer" className="pt-14 sm:pt-20 pb-4">
        <main data-view="contact" className="mx-auto max-w-7xl px-4 sm:px-6">
          <PreschoolContactMailboxForm />
        </main>
        <PreschoolFooter embeddedInContactScene />
      </SceneSection>
    </div>
  );
}

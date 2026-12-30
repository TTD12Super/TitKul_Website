"use client";

import React, { useEffect, useRef, useState } from "react";

/**
 * 60fps Scroll-Linked Camera & Live Elevation Altimeter HUD for the
 * Sky (+120m) -> Meadow (0m) -> Underground (-25m) Landing Page Journey!
 */
export function ScrollDepthStage({ children }: { children: React.ReactNode }) {
  const stageRef = useRef<HTMLDivElement | null>(null);
  const [realmInfo, setRealmInfo] = useState<{
    altitudeLabel: string;
    realmName: string;
    accent: string;
    activeIdx: 0 | 1 | 2;
  }>({
    altitudeLabel: "+120m",
    realmName: "Tầng Bầu Trời",
    accent: "#209CEE",
    activeIdx: 0,
  });

  useEffect(() => {
    let rafId = 0;
    const update = () => {
      const y = window.scrollY || 0;
      const docH = Math.max(1, document.documentElement.scrollHeight - window.innerHeight);
      const ratio = Math.min(1, Math.max(0, y / docH));

      if (stageRef.current) {
        stageRef.current.style.setProperty("--pk-scroll-y", `${Math.min(y, 1400)}px`);
      }

      if (ratio < 0.32) {
        const meters = Math.round(120 - (ratio / 0.32) * 105);
        setRealmInfo({
          altitudeLabel: `+${meters}m`,
          realmName: "Bầu trời nắng ấm",
          accent: "#209CEE",
          activeIdx: 0,
        });
      } else if (ratio < 0.66) {
        const meters = Math.round(15 - ((ratio - 0.32) / 0.34) * 15);
        setRealmInfo({
          altitudeLabel: `${meters}m`,
          realmName: "Đồng cỏ & Sân trường",
          accent: "#39A845",
          activeIdx: 1,
        });
      } else {
        const meters = Math.max(1, Math.round(((ratio - 0.66) / 0.34) * 24));
        setRealmInfo({
          altitudeLabel: `-${meters}m`,
          realmName: "Hang Chuột Chũi",
          accent: "#D97724",
          activeIdx: 2,
        });
      }
    };

    const onScroll = () => {
      cancelAnimationFrame(rafId);
      rafId = requestAnimationFrame(update);
    };

    update();
    window.addEventListener("scroll", onScroll, { passive: true });

    let mouseRaf = 0;
    const onMouseMove = (e: MouseEvent) => {
      cancelAnimationFrame(mouseRaf);
      mouseRaf = requestAnimationFrame(() => {
        if (!stageRef.current) return;
        const nx = (e.clientX / Math.max(1, window.innerWidth) - 0.5) * 2; // -1 .. 1
        const ny = (e.clientY / Math.max(1, window.innerHeight) - 0.5) * 2;
        stageRef.current.style.setProperty("--pk-mx", `${(nx * 18).toFixed(1)}px`);
        stageRef.current.style.setProperty("--pk-my", `${(ny * 12).toFixed(1)}px`);
      });
    };
    window.addEventListener("mousemove", onMouseMove, { passive: true });

    return () => {
      cancelAnimationFrame(rafId);
      cancelAnimationFrame(mouseRaf);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("mousemove", onMouseMove);
    };
  }, []);

  return (
    <div ref={stageRef} className="relative">
      {children}

      {/* Floating Altimeter / Depth Gauge on Right Edge (Desktop 1280px+) */}
      <aside
        aria-label="Thước đo độ cao hành trình khám phá"
        className="hidden xl:flex fixed right-3.5 top-1/2 -translate-y-1/2 z-40 flex-col items-center gap-2 rounded-3xl border-2 border-white/90 bg-[#fffdf6]/92 px-3 py-3.5 shadow-[0_10px_28px_rgba(24,59,86,0.18)] backdrop-blur-xs"
      >
        <span
          className="rounded-xl px-2 py-0.5 text-xs font-extrabold text-white"
          style={{ backgroundColor: realmInfo.accent }}
        >
          {realmInfo.altitudeLabel}
        </span>
        <span className="text-[10px] font-extrabold text-[#183b56] text-center max-w-[74px] leading-tight">
          {realmInfo.realmName}
        </span>
        <div className="my-1 flex flex-col items-center gap-2">
          <a
            href="#tang-bau-troi"
            title="Tầng Bầu trời"
            className={`grid h-8 w-8 place-items-center rounded-full border-2 text-xs transition ${
              realmInfo.activeIdx === 0
                ? "border-[#209cee] bg-[#e3f6ff] scale-110"
                : "border-slate-200 bg-white opacity-70 hover:opacity-100"
            }`}
          >
            ☀️
          </a>
          <span className="h-3 w-0.5 bg-slate-300" aria-hidden="true" />
          <a
            href="#tang-mat-dat"
            title="Tầng Mặt đất"
            className={`grid h-8 w-8 place-items-center rounded-full border-2 text-xs transition ${
              realmInfo.activeIdx === 1
                ? "border-[#40b96c] bg-[#e9fbe9] scale-110"
                : "border-slate-200 bg-white opacity-70 hover:opacity-100"
            }`}
          >
            🐃
          </a>
          <span className="h-3 w-0.5 bg-slate-300" aria-hidden="true" />
          <a
            href="#tang-long-dat"
            title="Tầng Lòng đất"
            className={`grid h-8 w-8 place-items-center rounded-full border-2 text-xs transition ${
              realmInfo.activeIdx === 2
                ? "border-[#e07c24] bg-[#fff2df] scale-110"
                : "border-slate-200 bg-white opacity-70 hover:opacity-100"
            }`}
          >
            🔦
          </a>
        </div>
      </aside>
    </div>
  );
}

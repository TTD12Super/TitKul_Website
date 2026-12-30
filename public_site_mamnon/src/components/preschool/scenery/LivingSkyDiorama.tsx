"use client";

import React from "react";

/**
 * TẦNG 1 — LIVING SKY DIORAMA
 * Pure razor-sharp vector + atmospheric lighting (ZERO static AI raster image!):
 * - Radiant Sun with rotating volumetric sunbeams & breathing golden corona
 * - Flocks of articulated birds flapping wings & flying across the full viewport (L->R and R->L)
 * - 4 depth-planes of drifting cumulus clouds + distant hot-air balloons
 */
export function LivingSkyDiorama({ variant = "hero" }: { variant?: "hero" | "horizon" }) {
  return (
    <div
      className="pointer-events-none absolute inset-0 overflow-hidden select-none"
      aria-hidden="true"
    >
      {/* Layer 0: Rich atmospheric sky gradient (no AI artifacts, crisp 4K depth) */}
      <div
        className="absolute inset-0"
        style={{
          background:
            variant === "hero"
              ? "linear-gradient(180deg, #1E8FE1 0%, #49B6F5 34%, #8FDDFF 68%, #DFF7FF 90%, #FFF9E6 100%)"
              : "linear-gradient(180deg, #DFF7FF 0%, #B8ECFF 42%, #D9F7BE 78%, #9BE15D 100%)",
        }}
      />

      {/* Layer 1: Giant Radiant Sun + Rotating Volumetric God-Rays */}
      {variant === "hero" && (
        <div
          className="absolute -top-16 right-[-40px] sm:top-2 sm:right-[4%] lg:right-[6%] w-[340px] h-[340px] sm:w-[480px] sm:h-[480px]"
          style={{
            transform: "translate3d(calc(var(--pk-mx, 0px) * -0.6), calc(var(--pk-scroll-y, 0px) * 0.16 + var(--pk-my, 0px) * -0.5), 0)",
          }}
        >
          {/* Wide sweeping sunbeam rays across the sky */}
          <div className="pk-sun-rays-spin absolute -inset-36 sm:-inset-52 opacity-55">
            <svg viewBox="0 0 600 600" className="w-full h-full">
              <defs>
                <radialGradient id="pkSunRayGrad" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stopColor="#FFF6B3" stopOpacity="0.95" />
                  <stop offset="45%" stopColor="#FFE066" stopOpacity="0.42" />
                  <stop offset="100%" stopColor="#FFE066" stopOpacity="0" />
                </radialGradient>
              </defs>
              {Array.from({ length: 16 }, (_, i) => i * 22.5).map((deg) => (
                <polygon
                  key={deg}
                  points="300,300 268,0 332,0"
                  fill="url(#pkSunRayGrad)"
                  transform={`rotate(${deg} 300 300)`}
                />
              ))}
            </svg>
          </div>

          {/* Counter-rotating secondary shimmer rays */}
          <div className="pk-sun-rays-counter absolute -inset-24 sm:-inset-32 opacity-45">
            <svg viewBox="0 0 500 500" className="w-full h-full">
              <defs>
                <radialGradient id="pkSunRayInner" cx="50%" cy="50%" r="50%">
                  <stop offset="0%" stopColor="#FFFFFF" stopOpacity="0.9" />
                  <stop offset="55%" stopColor="#FFD43B" stopOpacity="0.35" />
                  <stop offset="100%" stopColor="#FFD43B" stopOpacity="0" />
                </radialGradient>
              </defs>
              {Array.from({ length: 12 }, (_, i) => i * 30 + 15).map((deg) => (
                <polygon
                  key={deg}
                  points="250,250 232,10 268,10"
                  fill="url(#pkSunRayInner)"
                  transform={`rotate(${deg} 250 250)`}
                />
              ))}
            </svg>
          </div>

          {/* Breathing Golden Corona & Sun Core */}
          <div className="pk-sun-pulse absolute inset-16 sm:inset-24 rounded-full bg-gradient-to-br from-[#FFFBE0] via-[#FFD83D] to-[#FF9F1C] shadow-[0_0_90px_28px_rgba(255,220,75,0.68)] flex items-center justify-center">
            <div className="w-[82%] h-[82%] rounded-full border-2 border-white/50 bg-gradient-to-b from-[#FFFDF0] via-[#FFE156] to-[#FFB72B]" />
          </div>
        </div>
      )}

      {/* Subtle Rainbow Arc in Hero Sky */}
      {variant === "hero" && (
        <svg
          viewBox="0 0 1440 460"
          className="absolute top-6 left-0 w-full h-[360px] sm:h-[460px] opacity-40"
          preserveAspectRatio="xMidYMin slice"
        >
          <defs>
            <linearGradient id="pkRainbowFade" x1="0%" y1="0%" x2="100%" y2="0%">
              <stop offset="0%" stopColor="#ffffff" stopOpacity="0" />
              <stop offset="20%" stopColor="#ffffff" stopOpacity="1" />
              <stop offset="80%" stopColor="#ffffff" stopOpacity="1" />
              <stop offset="100%" stopColor="#ffffff" stopOpacity="0" />
            </linearGradient>
            <mask id="pkRainbowMask">
              <rect width="1440" height="460" fill="url(#pkRainbowFade)" />
            </mask>
          </defs>
          <g mask="url(#pkRainbowMask)" fill="none" strokeLinecap="round">
            <path d="M120,440 C360,70 1080,70 1320,440" stroke="#FF6B6B" strokeWidth="14" />
            <path d="M134,440 C368,88 1072,88 1306,440" stroke="#FFB84D" strokeWidth="14" />
            <path d="M148,440 C376,106 1064,106 1292,440" stroke="#FFE66D" strokeWidth="14" />
            <path d="M162,440 C384,124 1056,124 1278,440" stroke="#6BCB77" strokeWidth="14" />
            <path d="M176,440 C392,142 1048,142 1264,440" stroke="#4D96FF" strokeWidth="14" />
          </g>
        </svg>
      )}

      {/* Layer 2: Continuous Parallax Cloud Banks Drifting Across Sky */}
      <div
        className="absolute inset-x-0 top-[10%] h-44 opacity-75"
        style={{ transform: "translate3d(calc(var(--pk-mx, 0px) * 0.75), calc(var(--pk-scroll-y, 0px) * 0.1), 0)" }}
      >
        <div className="pk-traverse-lr-slow absolute top-2 left-0">
          <CloudCluster scale={0.85} tint="#F3FBFF" />
        </div>
        <div className="pk-traverse-lr-slow absolute top-12 left-0" style={{ animationDelay: "-28s" }}>
          <CloudCluster scale={0.7} tint="#EAF8FF" />
        </div>
      </div>

      {/* Distant Drifting Hot-Air Balloons */}
      <div
        className="absolute left-[6%] top-[28%] hidden sm:block pk-anim-balloon"
        style={{ transform: "translate3d(0, calc(var(--pk-scroll-y, 0px) * -0.08), 0)" }}
      >
        <HotAirBalloonSvg primary="#FF6B6B" secondary="#FFD93D" accent="#4D96FF" size={84} />
      </div>
      <div
        className="absolute right-[7%] top-[44%] hidden md:block pk-anim-balloon"
        style={{ animationDelay: "-2.4s" }}
      >
        <HotAirBalloonSvg primary="#4D96FF" secondary="#6BCB77" accent="#FFB84D" size={64} />
      </div>

      {/* Layer 3: FLOCKS OF ARTICULATED BIRDS FLYING LEFT->RIGHT AND RIGHT->LEFT! */}
      {/* Flock A1: Flying Left -> Right across upper sky (visible immediately at ~26vw!) */}
      <div className="pk-bird-fly-lr-1 absolute top-[13%] left-0" style={{ animationDelay: "-6.5s" }}>
        <div className="flex items-center gap-6">
          <FlappingBird color="#FFFFFF" wingColor="#D8F1FF" size={40} delay="0s" />
          <FlappingBird color="#FFFFFF" wingColor="#CBEBFF" size={30} delay="-0.22s" className="mt-5" />
          <FlappingBird color="#FFF9E6" wingColor="#FFE8A3" size={26} delay="-0.45s" className="-mt-4" />
        </div>
      </div>

      {/* Flock A2: Second wave Left -> Right */}
      <div className="pk-bird-fly-lr-1 absolute top-[22%] left-0" style={{ animationDelay: "-17.5s" }}>
        <div className="flex items-center gap-5">
          <FlappingBird color="#FFFFFF" wingColor="#D8F1FF" size={32} delay="-0.15s" />
          <FlappingBird color="#FFFFFF" wingColor="#BFE6FF" size={24} delay="-0.38s" className="mt-3" />
        </div>
      </div>

      {/* Flock B: Flying Right -> Left across mid sky (visible immediately at ~62vw!) */}
      <div className="pk-bird-fly-rl-1 absolute top-[29%] left-0" style={{ animationDelay: "-9.5s" }}>
        <div className="flex items-center gap-8" style={{ transform: "scaleX(-1)" }}>
          <FlappingBird color="#164E78" wingColor="#2D8CE0" size={36} delay="-0.1s" />
          <FlappingBird color="#1E6499" wingColor="#52AEFF" size={28} delay="-0.35s" className="mt-4" />
          <FlappingBird color="#1E6499" wingColor="#7CC4FF" size={23} delay="-0.55s" className="-mt-3" />
        </div>
      </div>

      {/* Flock C: Swallow pair gliding Left -> Right lower sky */}
      <div className="pk-bird-fly-lr-2 absolute top-[48%] left-0" style={{ animationDelay: "-13s" }}>
        <div className="flex items-center gap-5">
          <FlappingBird color="#184E77" wingColor="#34A0A4" size={33} delay="-0.18s" />
          <FlappingBird color="#1E6091" wingColor="#52B69A" size={25} delay="-0.4s" className="-mt-5" />
        </div>
      </div>

      {/* Flock D (for About / Lower Sky section): Flying Right -> Left near treetops */}
      {variant === "horizon" && (
        <div className="pk-bird-fly-rl-2 absolute top-[18%] left-0" style={{ animationDelay: "-3s" }}>
          <div className="flex items-center gap-6" style={{ transform: "scaleX(-1)" }}>
            <FlappingBird color="#1D5B8C" wingColor="#4EA8DE" size={36} delay="0s" />
            <FlappingBird color="#1D5B8C" wingColor="#64DFDF" size={28} delay="-0.25s" className="mt-4" />
            <FlappingBird color="#1D5B8C" wingColor="#4EA8DE" size={24} delay="-0.5s" className="-mt-3" />
          </div>
        </div>
      )}

      {/* Horizon Distant Hills & Kindergarten Village Silhouette on About Section */}
      {variant === "horizon" && (
        <svg
          viewBox="0 0 1440 320"
          className="absolute bottom-0 left-0 w-full h-56 sm:h-72"
          preserveAspectRatio="none"
        >
          <path d="M0,190 Q320,110 700,175 T1440,145 L1440,320 L0,320 Z" fill="#A7E87B" />
          <path d="M0,235 Q420,165 860,225 T1440,205 L1440,320 L0,320 Z" fill="#7AC74F" />
        </svg>
      )}

      {/* Foreground Soft Drifting Cloud Bank at bottom of Hero */}
      {variant === "hero" && (
        <div className="absolute inset-x-0 bottom-0 h-28 sm:h-36">
          <svg viewBox="0 0 1440 150" className="w-full h-full" preserveAspectRatio="none">
            <path
              d="M0,96 C110,48 230,52 330,90 C430,36 580,38 690,88 C800,32 960,36 1070,88 C1180,44 1320,48 1440,84 L1440,150 L0,150 Z"
              fill="rgba(255,255,255,0.72)"
            />
            <path
              d="M0,116 C140,76 280,82 400,114 C520,68 680,72 800,114 C920,70 1090,74 1210,112 C1310,82 1390,86 1440,104 L1440,150 L0,150 Z"
              fill="#E8F9FF"
            />
          </svg>
        </div>
      )}
    </div>
  );
}

function CloudCluster({ scale = 1, tint = "#FFFFFF" }: { scale?: number; tint?: string }) {
  return (
    <svg
      width={280 * scale}
      height={105 * scale}
      viewBox="0 0 280 105"
      fill="none"
    >
      <path
        d="M42,88 C22,88 8,74 8,57 C8,41 21,28 37,27 C45,12 63,4 82,7 C98,2 119,6 131,19 C145,12 165,14 176,27 C195,25 214,36 218,53 C234,54 246,66 246,80 C246,85 242,88 236,88 Z"
        fill={tint}
        opacity="0.92"
      />
    </svg>
  );
}

function HotAirBalloonSvg({
  primary,
  secondary,
  accent,
  size = 80,
}: {
  primary: string;
  secondary: string;
  accent: string;
  size?: number;
}) {
  return (
    <svg width={size} height={size * 1.28} viewBox="0 0 100 128" fill="none">
      <path
        d="M50,6 C22,6 6,28 6,54 C6,78 27,92 37,103 L63,103 C73,92 94,78 94,54 C94,28 78,6 50,6 Z"
        fill={primary}
      />
      <path
        d="M50,6 C34,6 24,28 24,54 C24,78 36,92 42,103 L58,103 C64,92 76,78 76,54 C76,28 66,6 50,6 Z"
        fill={secondary}
      />
      <path
        d="M50,6 C43,6 39,28 39,54 C39,78 44,92 46,103 L54,103 C56,92 61,78 61,54 C61,28 57,6 50,6 Z"
        fill={accent}
      />
      <line x1="40" y1="103" x2="42" y2="113" stroke="#6E4726" strokeWidth="2" />
      <line x1="60" y1="103" x2="58" y2="113" stroke="#6E4726" strokeWidth="2" />
      <rect x="38" y="112" width="24" height="14" rx="4" fill="#B57233" />
    </svg>
  );
}

function FlappingBird({
  color,
  wingColor,
  size = 34,
  delay = "0s",
  className = "",
}: {
  color: string;
  wingColor: string;
  size?: number;
  delay?: string;
  className?: string;
}) {
  return (
    <svg
      width={size}
      height={size * 0.72}
      viewBox="0 0 64 46"
      fill="none"
      className={`pk-bird-bob ${className}`}
      style={{ animationDelay: delay }}
    >
      {/* Back wing */}
      <path
        d="M28,22 C20,6 10,4 4,10 C12,14 18,19 23,24 Z"
        fill={wingColor}
        className="pk-bird-wing-back"
        style={{ animationDelay: delay }}
      />
      {/* Streamlined bird body & forked swallow tail */}
      <path
        d="M12,25 C20,19 36,18 48,22 C52,23 55,25 57,26 C53,28 49,30 43,31 C30,32 19,30 12,25 Z"
        fill={color}
      />
      <polygon points="14,25 2,19 6,25 2,31" fill={color} />
      {/* Beak & eye */}
      <polygon points="56,24 63,26 56,28" fill="#FFB703" />
      <circle cx="51" cy="24.5" r="1.5" fill="#0F2942" />
      {/* Front articulated flapping wing */}
      <path
        d="M27,25 C22,7 12,2 5,8 C13,15 19,21 22,27 Z"
        fill={wingColor}
        className="pk-bird-wing-front"
        style={{ animationDelay: delay }}
      />
    </svg>
  );
}

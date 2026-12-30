"use client";

import React from "react";

export function LivingMeadowDiorama({
  scene = "pasture",
}: {
  scene?: "pasture" | "playground" | "forest";
}) {
  const isForest = scene === "forest";

  return (
    <div
      className="pointer-events-none absolute inset-0 overflow-hidden select-none"
      aria-hidden="true"
    >
      {/* Layer 0: Warm Golden-Hour Vietnamese Countryside Sky-to-Valley Gradient */}
      <div
        className="absolute inset-0"
        style={{
          background: isForest
            ? "linear-gradient(180deg, #C8F4B4 0%, #86CF5E 38%, #4F9A39 76%, #356E27 100%)"
            : "linear-gradient(180deg, #CCF2FF 0%, #FFFBE6 28%, #C5F08D 58%, #7AC746 86%, #4D9A2A 100%)",
        }}
      />

      {/* Soft Sunlight Shafts diagonal across the countryside valley */}
      <div
        className="absolute inset-0 opacity-35"
        style={{
          background:
            "repeating-linear-gradient(118deg, rgba(255,248,196,0.42) 0px, rgba(255,248,196,0.42) 70px, transparent 70px, transparent 190px)",
        }}
      />

      {/* Layer 1: Distant Layered Vietnamese Karst Mountains & Terraced Hills (Parallax) */}
      <svg
        viewBox="0 0 1440 460"
        className="absolute top-0 left-0 w-full h-[380px] sm:h-[460px]"
        preserveAspectRatio="none"
        style={{
          transform:
            "translate3d(calc(var(--pk-mx, 0px) * -0.45), calc(var(--pk-scroll-y, 0px) * 0.05), 0)",
        }}
      >
        {/* Far blue-green misty karst peaks */}
        <path
          d="M0,230 Q110,95 245,195 Q390,65 560,185 Q720,90 890,190 Q1075,60 1245,175 Q1350,115 1440,165 L1440,460 L0,460 Z"
          fill={isForest ? "#7BC66A" : "#9ED8C8"}
          opacity="0.65"
        />
        {/* Mid-far sunlit emerald rice-terrace hills */}
        <path
          d="M0,285 Q240,175 520,255 T1040,235 T1440,240 L1440,460 L0,460 Z"
          fill={isForest ? "#5FA943" : "#96DC63"}
          opacity="0.9"
        />
        {/* Golden ripe rice-field ribbon in the valley */}
        {!isForest && (
          <path
            d="M0,335 Q360,275 740,322 T1440,305 L1440,460 L0,460 Z"
            fill="#DCEB6A"
            opacity="0.7"
          />
        )}
      </svg>

      {/* Flying swallows over the countryside fields */}
      <div className="pk-bird-fly-lr-2 absolute top-[12%] left-0 opacity-80" style={{ animationDelay: "-5s" }}>
        <svg width="76" height="32" viewBox="0 0 76 32" fill="none">
          <path d="M4,18 Q14,6 24,16 Q34,6 44,18" stroke="#235742" strokeWidth="2.6" strokeLinecap="round" />
          <path d="M42,10 Q50,2 58,9 Q66,2 74,10" stroke="#235742" strokeWidth="2.2" strokeLinecap="round" />
        </svg>
      </div>

      {/* =====================================================================
       * LAYER 2: FULL COUNTRYSIDE VISTA (KARST MOUNTAINS + VILLAGE + 2 LANES)
       * =================================================================== */}
      <div className="absolute inset-x-0 bottom-0 h-[400px] sm:h-[440px]">
        <svg
          viewBox="0 0 1440 440"
          className="w-full h-full"
          preserveAspectRatio="xMidYMax slice"
        >
          {/* Distant Misty Vietnamese Karst Mountains right behind the village horizon! */}
          <path
            d="M0,185 Q95,88 210,162 Q335,62 470,158 Q610,76 755,164 Q895,58 1035,156 Q1180,82 1310,152 Q1385,108 1440,145 L1440,260 L0,260 Z"
            fill={isForest ? "#6AB85A" : "#8CCBBF"}
            opacity="0.78"
          />
          <path
            d="M0,206 Q190,136 390,190 T790,184 T1190,188 T1440,178 L1440,280 L0,280 Z"
            fill={isForest ? "#5AA342" : "#97DC63"}
            opacity="0.92"
          />
          {/* Sunlit Golden Rice-Field Ribbon along the foothills */}
          {!isForest && (
            <path
              d="M0,218 Q360,184 740,212 T1440,202 L1440,265 L0,265 Z"
              fill="#E5EE6B"
              opacity="0.82"
            />
          )}

          {/* Upper green village terrace */}
          <path
            d="M0,228 Q360,192 740,222 T1440,210 L1440,440 L0,440 Z"
            fill={isForest ? "#4C9034" : "#7EC948"}
          />

          {/* Left: Swaying Bamboo Grove (Lũy tre xanh), Banyan Tree & Golden Haystacks (Đống rơm) */}
          <g className="pk-tree-sway" style={{ transformOrigin: "80px 290px" }}>
            <path d="M48,290 Q38,202 24,128" stroke="#2F7A2B" strokeWidth="5.5" fill="none" strokeLinecap="round" />
            <path d="M64,290 Q60,194 54,114" stroke="#3E9638" strokeWidth="6" fill="none" strokeLinecap="round" />
            <path d="M80,290 Q88,202 104,132" stroke="#2F7A2B" strokeWidth="5" fill="none" strokeLinecap="round" />
            <path d="M94,290 Q108,215 126,154" stroke="#49A842" strokeWidth="4.5" fill="none" strokeLinecap="round" />
            <ellipse cx="24" cy="136" rx="18" ry="5.5" transform="rotate(-24 24 136)" fill="#55BC4A" />
            <ellipse cx="54" cy="120" rx="20" ry="6" transform="rotate(-8 54 120)" fill="#68CE5C" />
            <ellipse cx="102" cy="138" rx="18" ry="5.5" transform="rotate(20 102 138)" fill="#55BC4A" />
            <ellipse cx="126" cy="158" rx="16" ry="5" transform="rotate(28 126 158)" fill="#68CE5C" />
          </g>

          {/* Village Banyan Tree & Golden Haystack (Cây đa & cây rơm vàng) */}
          <g className="pk-tree-sway" style={{ transformOrigin: "215px 276px", animationDelay: "-2.2s" }}>
            <path d="M204,278 L208,208 L226,208 L230,278 Z" fill="#6E4221" />
            <circle cx="188" cy="194" r="36" fill="#3C8D31" />
            <circle cx="242" cy="196" r="34" fill="#49A03D" />
            <circle cx="216" cy="166" r="42" fill="#5BB64D" />
          </g>
          {/* Traditional Vietnamese Golden Haystack */}
          <g transform="translate(275, 230)">
            <line x1="26" y1="-10" x2="26" y2="50" stroke="#6E4221" strokeWidth="4" strokeLinecap="round" />
            <path d="M2,48 C4,8 48,8 50,48 Z" fill="#F2BE42" stroke="#AD7A14" strokeWidth="2.2" />
            <path d="M8,36 Q26,28 44,36 M12,24 Q26,18 40,24" stroke="#D49B22" strokeWidth="2" fill="none" />
          </g>

          {/* Charming Spinning Garden Windmill in the open sunlit schoolyard! */}
          <g transform="translate(975, 190)">
            <polygon points="12,88 22,26 32,88" fill="#FFF4D4" stroke="#8C5327" strokeWidth="2.4" />
            <polygon points="10,28 22,12 34,28" fill="#E04F3E" stroke="#8F281D" strokeWidth="2.2" />
            <g transform="translate(22, 30)">
              <g className="pk-sun-rays-spin" style={{ animationDuration: "8s" }}>
                <rect x="-3" y="-28" width="6" height="56" rx="2.5" fill="#FFFDF6" stroke="#7D491B" strokeWidth="1.6" />
                <rect x="-28" y="-3" width="56" height="6" rx="2.5" fill="#FFFDF6" stroke="#7D491B" strokeWidth="1.6" />
                <circle cx="0" cy="0" r="4.5" fill="#FFD83D" stroke="#7D491B" strokeWidth="1.6" />
              </g>
            </g>
          </g>

          {/* Red-Tiled Vietnamese Kindergarten Schoolhouse with Flagpole on Right */}
          <g transform="translate(1125, 148)">
            <line x1="-24" y1="126" x2="-24" y2="18" stroke="#5E3A1E" strokeWidth="4" />
            <path d="M-22,20 Q-4,14 12,22 L12,40 Q-4,33 -22,39 Z" fill="#E63946" />
            <polygon points="-6,25 -4,29 0,29 -3,31 -2,35 -6,33 -10,35 -9,31 -12,29 -8,29" fill="#FFD166" />
            <rect x="0" y="50" width="205" height="78" rx="8" fill="#FFF6D6" stroke="#8C5327" strokeWidth="3" />
            <polygon points="-16,52 102,4 220,52" fill="#E04F3E" stroke="#8F281D" strokeWidth="3" strokeLinejoin="round" />
            <circle cx="102" cy="33" r="11" fill="#FFFDF5" stroke="#8F281D" strokeWidth="2.5" />
            <line x1="102" y1="33" x2="102" y2="26" stroke="#8F281D" strokeWidth="2" />
            <line x1="102" y1="33" x2="108" y2="33" stroke="#8F281D" strokeWidth="2" />
            <rect x="86" y="80" width="32" height="48" rx="15" fill="#B56E33" stroke="#6E3D16" strokeWidth="2.5" />
            {[20, 52, 132, 164].map((wx) => (
              <rect key={wx} x={wx} y="74" width="22" height="28" rx="8" fill="#8CE0FF" stroke="#6E3D16" strokeWidth="2.2" />
            ))}
          </g>

          {/* UPPER PATH (School Brick Walkway at y=276..292 for Teacher & Preschool Children!) */}
          <path
            d="M0,276 Q380,264 760,275 T1440,270 L1440,292 L0,292 Z"
            fill="#F4DCAC"
          />

          {/* Mid-foreground green meadow bank & sparkling Lotus Pond between Upper & Lower paths! */}
          <path
            d="M0,290 Q380,278 760,289 T1440,284 L1440,380 L0,380 Z"
            fill="#62B639"
          />
          {/* Sparkling Lotus Pond (Ao sen làng) */}
          <ellipse cx="760" cy="325" rx="145" ry="18" fill="#68D2E8" stroke="#45A5BD" strokeWidth="2.5" />
          {[680, 735, 795, 835].map((lx, i) => (
            <g key={lx} transform={`translate(${lx}, ${322 + (i % 2) * 5})`}>
              <ellipse cx="0" cy="4" rx="14" ry="5" fill="#3C9D4E" />
              <path d="M-5,2 L0,-7 L5,2 Z" fill="#FF7AA8" />
              <path d="M-9,3 L-3,-4 L1,3 Z" fill="#FFB3CE" />
            </g>
          ))}

          {/* LOWER PATH (Foreground Countryside Embankment at y=366..398 exclusively for Water Buffaloes & Nón Lá Kid!) */}
          <path
            d="M0,366 Q360,350 740,364 T1440,358 L1440,398 L0,398 Z"
            fill="#E7C687"
          />
          <path
            d="M0,390 Q360,376 740,388 T1440,382 L1440,440 L0,440 Z"
            fill="#439329"
          />
        </svg>

        {/* The school path and the lower pasture have separate baselines. */}
        <div className="absolute inset-x-0 bottom-[142px] h-28 overflow-hidden">
          <div className="pk-meadow-procession pk-meadow-procession--school absolute bottom-0 left-[14%] flex items-end gap-2">
            <MeadowFigure kind="child" height={51} delay="-0.5s" />
            <MeadowFigure kind="child" height={57} delay="-0.14s" />
            <MeadowFigure kind="teacher" height={86} />
          </div>
        </div>

        <div className="absolute inset-x-0 bottom-[42px] h-32 overflow-hidden">
          <div className="pk-meadow-procession pk-meadow-procession--herd absolute bottom-0 left-[31%] flex items-end gap-3">
            <MeadowFigure kind="water-buffalo" height={53} delay="-0.65s" />
            <MeadowFigure kind="water-buffalo" height={85} delay="-0.2s" />
          </div>
        </div>
      </div>

      {/* Layer 4: Foreground Swaying Wildflowers & Grass Blades */}
      <div className="absolute inset-x-0 bottom-0 h-11 sm:h-14">
        <svg viewBox="0 0 1440 64" className="w-full h-full" preserveAspectRatio="none">
          <path d="M0,34 Q180,16 360,34 T720,30 T1080,36 T1440,28 L1440,64 L0,64 Z" fill="#347D21" />
          {Array.from({ length: 26 }, (_, i) => i * 56 + 20).map((gx, idx) => (
            <g key={gx} transform={`translate(${gx}, 38)`} className="pk-anim-flower">
              <path d="M0,18 Q-5,2 -10,-8 M0,18 Q4,0 9,-10" stroke="#70C94B" strokeWidth="3" strokeLinecap="round" fill="none" />
              {idx % 3 === 0 && (
                <>
                  <circle cx="9" cy="-10" r="5" fill={idx % 2 === 0 ? "#FFD83D" : "#FF81B5"} />
                  <circle cx="9" cy="-10" r="2" fill="#FFFDF5" />
                </>
              )}
            </g>
          ))}
        </svg>
      </div>
    </div>
  );
}

function MeadowFigure({
  kind,
  height,
  delay,
}: {
  kind: "water-buffalo" | "teacher" | "child";
  height: number;
  delay?: string;
}) {
  const buffalo = kind === "water-buffalo";
  const teacher = kind === "teacher";
  const width = Math.round(height * (buffalo ? 1.65 : 0.64));

  return (
    <span className="pk-meadow-figure relative isolate block shrink-0">
      <svg
        width={width}
        height={height}
        viewBox={buffalo ? "0 0 132 80" : "0 0 64 100"}
        className="pk-meadow-figure__image relative block overflow-visible"
        style={{ animationDelay: delay }}
        fill="none"
        strokeLinecap="round"
        strokeLinejoin="round"
      >
        {buffalo ? <MeadowBuffalo /> : <MeadowWalker teacher={teacher} />}
      </svg>
    </span>
  );
}

function MeadowBuffalo() {
  return (
    <g stroke="#303443" strokeWidth="2.5">
      <path className="pk-tail-swish" style={{ transformOrigin: "23px 38px" }} d="M23 38C10 39 9 47 8 56" />
      <path d="M6 54Q12 54 10 63Q4 64 6 54Z" fill="#45465F" />
      {[
        { x: 39, back: true, far: true },
        { x: 82, back: false, far: true },
        { x: 32, back: false, far: false },
        { x: 76, back: true, far: false },
      ].map(({ x, back, far }) => (
        <g key={x} className={back ? "pk-meadow-stride-back" : "pk-meadow-stride-front"} style={{ transformOrigin: `${x}px 55px` }}>
          <path d={`M${x - 5} 50 C${x - 6} 59 ${x - 4} 66 ${x - 6} 72 Q${x} 78 ${x + 6} 73 L${x + 9} 53Z`} fill={far ? "#626277" : "#85849A"} />
          <path d={`M${x - 6} 70 Q${x} 73 ${x + 7} 70 L${x + 6} 74 Q${x} 78 ${x - 6} 74Z`} fill="#45465F" />
        </g>
      ))}
      <path d="M17 43C19 26 45 20 68 24C80 25 88 31 98 33C112 36 115 52 103 58C91 65 78 60 65 62C45 67 14 66 17 43Z" fill="#85849A" />
      <path d="M26 40Q40 28 62 30" stroke="#ABA8BC" strokeWidth="4" />
      <path d="M92 39C87 22 96 16 103 14C98 22 99 28 104 33M109 35C115 30 119 23 118 17C127 25 124 37 117 42" fill="#FFE4AA" />
      <path d="M101 34C94 30 86 35 84 42C91 45 96 44 102 41" fill="#9D96AC" />
      <path d="M99 34C112 30 120 38 122 45C131 46 132 57 123 61C114 65 104 61 100 55C92 50 93 40 99 34Z" fill="#9D96AC" />
      <path d="M112 47C120 44 130 46 129 54C128 64 107 63 107 55C107 51 109 49 112 47Z" fill="#D8B0BA" />
      <circle cx="105" cy="42" r="4.5" fill="#FFF8E7" strokeWidth="1.5" />
      <circle cx="106" cy="42" r="2" fill="#303443" stroke="none" />
      <path d="M116 52h.5m7-.5h.5M115 57q4 3 7 0" strokeWidth="1.7" />
    </g>
  );
}

function MeadowWalker({ teacher }: { teacher: boolean }) {
  const outfit = teacher ? "#EE85AB" : "#58BDA1";
  const outline = "#52354B";
  const trousers = teacher ? "#FFE5BE" : "#4D7197";

  return (
    <g stroke={outline} strokeWidth="2.25">
      <path className="pk-meadow-stride-back" style={{ transformOrigin: "34px 64px" }} d="M29 61L40 62L39 83Q48 85 46 91Q45 94 31 92L28 83Z" fill={trousers} />
      <path className="pk-meadow-stride-front" style={{ transformOrigin: "29px 66px" }} d="M22 62L34 64L31 85Q41 86 39 93Q38 97 24 95L21 89Z" fill={trousers} />
      {!teacher && <path d="M21 36Q9 34 7 45L6 56Q6 64 17 64L24 61Z" fill="#F59B55" />}
      <path className="pk-meadow-stride-front" style={{ transformOrigin: "34px 44px" }} d="M33 41Q42 40 44 50L49 58Q50 64 44 65Q40 64 37 56L31 51Z" fill="#E9AA84" />
      <path
        d={teacher
          ? "M28 33C37 32 43 38 42 46L38 56C37 63 42 73 44 80C36 84 28 82 23 78C18 82 12 80 9 76C15 68 19 58 19 52C16 53 13 50 14 46C17 39 21 36 28 33Z"
          : "M27 34C35 32 43 37 43 45L39 51L40 64C34 69 22 68 17 63L17 52L12 49C13 42 20 36 27 34Z"}
        fill={outfit}
      />
      <path d="M24 39Q28 46 34 43M20 53Q22 49 23 46" stroke={teacher ? "#F9B6CB" : "#A2E2CC"} />
      <path d="M31 35C21 37 14 31 13 23C11 13 17 5 27 3C38 0 48 5 51 13C58 17 55 22 51 23C50 33 42 38 31 35Z" fill="#FFD4AA" />
      <path d={teacher
        ? "M15 23C9 23 8 16 12 12C14 3 25 0 34 2C44 2 51 8 51 14C42 15 35 11 32 8C28 16 21 20 15 23Z"
        : "M15 24C11 25 10 22 11 17C8 13 14 11 15 8C18 3 26 2 31 3C36 0 45 4 46 8C52 9 54 13 50 17C43 17 37 13 34 10C29 17 22 19 15 24Z"}
        fill={teacher ? "#533345" : "#664030"}
      />
      <path d="M22 23Q17 20 17 26Q17 30 22 30" fill="#FFD4AA" />
      <ellipse cx="38" cy="21" rx="2.15" ry="2.9" fill={outline} stroke="none" />
      <ellipse cx="46" cy="26" rx="3.4" ry="2.4" fill="#F1949B" stroke="none" />
      <path d="M36 28Q41 32 46 28" strokeWidth="1.65" />
    </g>
  );
}

"use client";

import React from "react";

/**
 * TẦNG 3 — GRAND SUBTERRANEAN CRYSTAL CAVERN & MOLE BURROW VILLAGE DIORAMA
 * Rich multi-layered underground cathedral depth:
 * - Layered geological strata arches, hanging lantern garlands, glowing crystal spires,
 *   pastel bioluminescent mushrooms, cozy arched wooden Hobbit-burrow doors on cavern walls,
 *   and an underground shimmering crystal stream!
 * - Two full-width cross-section wooden-timbered Mole Tunnels where Explorer Moles with
 *   glowing yellow headlamp beams actively walk across in both directions!
 */
export function LivingUndergroundDiorama({ deep = false }: { deep?: boolean }) {
  return (
    <div
      className="pointer-events-none absolute inset-0 overflow-hidden select-none"
      aria-hidden="true"
    >
      {/* Layer 0: Rich Multi-Stop Warm Subterranean Cavern Atmosphere */}
      <div
        className="absolute inset-0"
        style={{
          background: deep
            ? "radial-gradient(ellipse at 50% 42%, #8F4D25 0%, #633114 55%, #3C1B09 100%)"
            : "radial-gradient(ellipse at 50% 38%, #A55D2F 0%, #773E1B 52%, #4B230C 100%)",
        }}
      />

      {/* Layer 1A: Full-Width Geological Earth Strata Waves (scales cleanly to any section height!) */}
      <svg
        viewBox="0 0 1440 960"
        className="absolute inset-0 w-full h-full"
        preserveAspectRatio="none"
      >
        <path d="M0,150 Q360,95 720,155 T1440,130 L1440,390 L0,390 Z" fill="#85461F" opacity="0.5" />
        <path d="M0,410 Q420,350 840,420 T1440,388 L1440,680 L0,680 Z" fill="#673213" opacity="0.58" />
        <path d="M0,695 Q380,645 760,702 T1440,675 L1440,960 L0,960 Z" fill="#4A210B" opacity="0.72" />
      </svg>

      {/* Layer 1B: Viewport-Edge Cavern Rock Pillars, Banyan Roots, Glowing Lanterns, Hobbit-Burrow Doors & Faceted Crystals!
          Anchored at fixed pixel width on left & right edges so tall 2500px sections NEVER slice them off! */}
      <div className="hidden sm:block absolute inset-y-0 left-0 w-[170px] lg:w-[240px]">
        <CavernSideWall side="left" />
      </div>
      <div className="hidden sm:block absolute inset-y-0 right-0 w-[170px] lg:w-[240px]">
        <CavernSideWall side="right" />
      </div>

      {/* Layer 1C: Overhead Hanging String-Lantern Garland across the cavern ceiling & mid-arches */}
      <svg
        viewBox="0 0 1440 160"
        className="absolute inset-x-0 top-[94px] w-full h-[130px]"
        preserveAspectRatio="xMidYMin slice"
      >
        <defs>
          <radialGradient id="pkCeilingLanternHalo" cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FFF59D" stopOpacity="0.88" />
            <stop offset="48%" stopColor="#FFB74D" stopOpacity="0.34" />
            <stop offset="100%" stopColor="#FFB74D" stopOpacity="0" />
          </radialGradient>
        </defs>
        <path
          d="M40,8 Q360,72 720,24 Q1080,74 1400,10"
          stroke="#592C11"
          strokeWidth="3.5"
          fill="none"
        />
        {[160, 340, 520, 920, 1100, 1280].map((lx, idx) => (
          <g key={lx} transform={`translate(${lx}, ${30 + (idx % 2) * 18})`}>
            <line x1="0" y1="-22" x2="0" y2="4" stroke="#4D240B" strokeWidth="2.2" />
            <circle cx="0" cy="16" r="34" fill="url(#pkCeilingLanternHalo)" />
            <ellipse cx="0" cy="16" rx="9.5" ry="12.5" fill="#FFE566" stroke="#7D491B" strokeWidth="2" />
          </g>
        ))}
      </svg>

      {/* Mid-Section Mole Tunnel Band on tall multi-block Underground sections so News -> Cinema -> Owl HDSD also has live Explorer Moles! */}
      {!deep && (
        <div className="absolute inset-x-0 top-[46%] h-26 overflow-hidden opacity-95">
          <div
            className="absolute inset-x-0 top-4 h-[64px] border-y-[3px] border-[#B86B35]"
            style={{
              background:
                "linear-gradient(180deg, rgba(28,11,3,0.86) 0%, rgba(102,51,20,0.7) 52%, rgba(38,16,4,0.9) 100%)",
              boxShadow: "inset 0 6px 14px rgba(0,0,0,0.45)",
            }}
          />
          <div className="absolute inset-x-0 top-4 h-[64px] flex justify-around items-start">
            {[1, 2, 3, 4, 5, 6, 7].map((n) => (
              <div key={n} className="relative h-full flex items-start">
                <div className="w-3 h-full bg-[#8C4D23] border-x border-[#421E08]" />
                {n % 2 === 1 && (
                  <span className="ml-2 mt-1.5 h-2.5 w-2.5 rounded-full bg-[#FFE875] shadow-[0_0_10px_4px_rgba(255,232,117,0.75)]" />
                )}
              </div>
            ))}
          </div>
          <div
            className="pk-mole-tunnel-rl absolute top-3 left-0"
            style={{ animationDelay: "-4.5s" }}
          >
            <div style={{ transform: "scaleX(-1)" }}>
              <WalkingHeadlampMole accessory="book" />
            </div>
          </div>
          <div
            className="pk-mole-tunnel-lr absolute top-3 left-0"
            style={{ animationDelay: "-15s" }}
          >
            <WalkingHeadlampMole accessory="crystal" />
          </div>
        </div>
      )}

      {/* =====================================================================
       * LAYER 2: UPPER TIMBERED SUBTERRANEAN MOLE TUNNEL (Moles walking L -> R!)
       * =================================================================== */}
      <div className="absolute inset-x-0 top-[20px] sm:top-[26px] h-26 overflow-hidden">
        <div
          className="absolute inset-x-0 top-4 h-[68px] border-y-[3px] border-[#B86B35]"
          style={{
            background:
              "linear-gradient(180deg, rgba(28,11,3,0.88) 0%, rgba(102,51,20,0.72) 52%, rgba(42,18,5,0.9) 100%)",
            boxShadow: "inset 0 6px 14px rgba(0,0,0,0.45)",
          }}
        />
        {/* Timber Mine-Tunnel Arch Supports & Mini Hanging Tunnel Lamps */}
        <div className="absolute inset-x-0 top-4 h-[68px] flex justify-around items-start">
          {[1, 2, 3, 4, 5, 6, 7].map((n) => (
            <div key={n} className="relative h-full flex items-start">
              <div className="w-3 h-full bg-[#8C4D23] border-x border-[#421E08]" />
              {n % 2 === 0 && (
                <span className="ml-2 mt-1.5 h-2.5 w-2.5 rounded-full bg-[#FFE875] shadow-[0_0_10px_4px_rgba(255,232,117,0.75)]" />
              )}
            </div>
          ))}
        </div>

        {/* Explorer Mole #1 walking Left -> Right with sweeping headlamp beam */}
        <div
          className="pk-mole-tunnel-lr absolute top-3.5 left-0 flex items-end gap-16"
          style={{ animationDelay: "-8s" }}
        >
          <WalkingHeadlampMole accessory="crystal" />
        </div>

        {/* Explorer Mole #2 trailing Left -> Right carrying storybook */}
        <div
          className="pk-mole-tunnel-lr absolute top-3.5 left-0"
          style={{ animationDelay: "-20.5s" }}
        >
          <WalkingHeadlampMole accessory="book" />
        </div>
      </div>

      {/* =====================================================================
       * LAYER 3: LOWER CRYSTAL STREAM & MOLE TUNNEL (Moles walking R -> L!)
       * =================================================================== */}
      <div className="absolute inset-x-0 bottom-[18px] sm:bottom-[24px] h-28 overflow-hidden">
        <div
          className="absolute inset-x-0 bottom-3 h-[68px] border-y-[3px] border-[#B86B35]"
          style={{
            background:
              "linear-gradient(180deg, rgba(28,11,3,0.88) 0%, rgba(102,51,20,0.72) 52%, rgba(36,15,4,0.92) 100%)",
            boxShadow: "inset 0 6px 14px rgba(0,0,0,0.45)",
          }}
        />
        {/* Shimmering crystal rail along tunnel floor */}
        <div className="absolute inset-x-0 bottom-3 h-1.5 bg-gradient-to-r from-[#4DE3E8]/35 via-[#FFE055]/50 to-[#FF8EC6]/35" />

        {/* Explorer Mole #3 walking Right -> Left through lower tunnel */}
        <div
          className="pk-mole-tunnel-rl absolute bottom-3.5 left-0"
          style={{ animationDelay: "-10.5s" }}
        >
          <div style={{ transform: "scaleX(-1)" }}>
            <WalkingHeadlampMole accessory="letter" />
          </div>
        </div>

        {/* Explorer Mole #4 trailing Right -> Left */}
        <div
          className="pk-mole-tunnel-rl absolute bottom-3.5 left-0"
          style={{ animationDelay: "-23s" }}
        >
          <div style={{ transform: "scaleX(-1)" }}>
            <WalkingHeadlampMole accessory="crystal" />
          </div>
        </div>

        {/* Marching Ant Colony carrying glowing golden berries Left -> Right */}
        <div
          className="pk-mole-tunnel-lr-fast absolute bottom-3.5 left-0 flex items-center gap-5"
          style={{ animationDelay: "-6s" }}
        >
          <MarchingUndergroundAnt berryColor="#FFE055" />
          <MarchingUndergroundAnt berryColor="#4DE3E8" />
          <MarchingUndergroundAnt berryColor="#FF8EC6" />
        </div>

        {/* Pop-up Digging Mole peeking out of a soil mound on left & right margins */}
        <div className="hidden md:block absolute bottom-1 left-[5%]">
          <PopUpBurrowMole />
        </div>
      </div>

      {/* Layer 4: Floating Bioluminescent Fireflies / Crystal Sparks */}
      {[
        ["10%", "26%", "0s"],
        ["22%", "58%", "-1.4s"],
        ["78%", "32%", "-2.2s"],
        ["90%", "68%", "-0.8s"],
        ["50%", "16%", "-1.9s"],
        ["38%", "82%", "-2.7s"],
      ].map(([left, top, delay], idx) => (
        <span
          key={idx}
          className="pk-anim-star absolute h-2.5 w-2.5 rounded-full bg-[#FFE875] shadow-[0_0_12px_4px_rgba(255,232,117,0.75)]"
          style={{ left, top, animationDelay: delay }}
        />
      ))}
    </div>
  );
}

function WalkingHeadlampMole({
  accessory = "crystal",
}: {
  accessory?: "crystal" | "book" | "letter";
}) {
  return (
    <svg width="190" height="68" viewBox="0 0 190 68" fill="none" className="pk-walker-bob">
      <defs>
        <linearGradient id="pkMoleBeam" x1="0%" y1="50%" x2="100%" y2="50%">
          <stop offset="0%" stopColor="#FFF59D" stopOpacity="0.88" />
          <stop offset="58%" stopColor="#FFE066" stopOpacity="0.32" />
          <stop offset="100%" stopColor="#FFE066" stopOpacity="0" />
        </linearGradient>
      </defs>

      {/* Projected Cone of Warm Headlamp Light illuminating the tunnel ahead */}
      <polygon points="88,21 189,3 189,50" fill="url(#pkMoleBeam)" />

      {/* Back stepping foot */}
      <g className="pk-leg-swing-b" style={{ transformOrigin: "44px 52px" }}>
        <ellipse cx="44" cy="59" rx="8" ry="4.5" fill="#E8B89A" stroke="#3B2114" strokeWidth="1.8" />
      </g>

      {/* Velvet-Brown Mole Body */}
      <ellipse cx="56" cy="41" rx="28" ry="19" fill="#6D4C3D" stroke="#331E14" strokeWidth="2.4" />
      <ellipse cx="58" cy="45" rx="18" ry="12" fill="#D7B49E" />

      {/* Front stepping foot */}
      <g className="pk-leg-swing-a" style={{ transformOrigin: "66px 52px" }}>
        <ellipse cx="66" cy="59" rx="8.5" ry="4.5" fill="#F3CBB2" stroke="#3B2114" strokeWidth="1.8" />
      </g>

      {accessory === "crystal" && (
        <polygon points="34,26 42,10 50,27" fill="#4DE3E8" stroke="#183B56" strokeWidth="1.8" />
      )}
      {accessory === "book" && (
        <rect x="30" y="18" width="16" height="13" rx="2.5" fill="#FF81B5" stroke="#FFFDF5" strokeWidth="1.8" />
      )}
      {accessory === "letter" && (
        <rect x="29" y="19" width="18" height="12" rx="2" fill="#FFFDF5" stroke="#209CEE" strokeWidth="1.8" />
      )}

      {/* Mole Snout & Wiggling Pink Star Nose */}
      <path d="M72,27 C88,28 97,36 97,43 C97,49 87,53 73,52 Z" fill="#7D5847" stroke="#331E14" strokeWidth="2.2" />
      <circle cx="97" cy="42" r="4.8" fill="#FF7AA8" stroke="#8C284E" strokeWidth="1.8" />
      <circle cx="81" cy="36" r="4.5" fill="#FFFDF5" stroke="#FFB703" strokeWidth="2" />
      <circle cx="82" cy="36" r="2" fill="#1E120C" />
      <path d="M78,46 Q84,50 89,46" stroke="#331E14" strokeWidth="2" strokeLinecap="round" />

      {/* Digging front claw swinging */}
      <g className="pk-leg-swing-b" style={{ transformOrigin: "72px 46px" }}>
        <ellipse cx="78" cy="50" rx="7" ry="4.5" transform="rotate(14 78 50)" fill="#F3CBB2" stroke="#3B2114" strokeWidth="1.8" />
      </g>

      {/* Miner Helmet + Glowing Headlamp */}
      <path d="M62,27 C63,13 87,13 90,27 Z" fill="#FFD83D" stroke="#7D491B" strokeWidth="2.2" />
      <line x1="59" y1="27" x2="93" y2="27" stroke="#E07C1F" strokeWidth="3" strokeLinecap="round" />
      <circle cx="89" cy="21" r="4.5" fill="#FFFBE0" stroke="#7D491B" strokeWidth="1.8" />
    </svg>
  );
}

function PopUpBurrowMole() {
  return (
    <svg width="86" height="68" viewBox="0 0 86 68" fill="none">
      <g className="pk-mole-popup">
        <path d="M25,56 C25,24 61,24 61,56 Z" fill="#6D4C3D" stroke="#331E14" strokeWidth="2.2" />
        <path d="M28,32 C30,18 56,18 58,32 Z" fill="#FFD83D" stroke="#7D491B" strokeWidth="2" />
        <circle cx="37" cy="39" r="2.6" fill="#1E120C" />
        <circle cx="49" cy="39" r="2.6" fill="#1E120C" />
        <ellipse cx="43" cy="44" rx="5" ry="3.6" fill="#FF7AA8" />
      </g>
      <path d="M8,62 C16,47 70,47 78,62 Z" fill="#A45A2A" stroke="#4D260E" strokeWidth="2.2" />
    </svg>
  );
}

function MarchingUndergroundAnt({ berryColor }: { berryColor: string }) {
  return (
    <svg width="42" height="32" viewBox="0 0 44 34" fill="none" className="pk-walker-bob">
      <circle cx="20" cy="11" r="6.5" fill={berryColor} opacity="0.92" />
      <ellipse cx="11" cy="22" rx="6" ry="4.5" fill="#C95B2B" />
      <ellipse cx="21" cy="21" rx="4.5" ry="3.8" fill="#D96A38" />
      <circle cx="31" cy="19" r="5.5" fill="#E87A46" />
      <circle cx="33" cy="18" r="1.3" fill="#1F0D05" />
      <path d="M10,26 L7,32 M20,25 L19,32 M23,25 L26,32" stroke="#4F1E09" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

/**
 * Viewport-edge anchored subterranean cavern pillar + roots + Hobbit burrow doors + glowing crystals & lanterns
 * Uses fixed horizontal coordinates (0..240px) so it is always visible along the left & right cavern walls!
 */
function CavernSideWall({ side }: { side: "left" | "right" }) {
  const isRight = side === "right";
  const haloId = `pkWallHalo_${side}`;
  const cyanId = `pkWallCyan_${side}`;
  const pinkId = `pkWallPink_${side}`;
  const violetId = `pkWallViolet_${side}`;

  return (
    <div
      className="relative h-full w-full"
      style={isRight ? { transform: "scaleX(-1)" } : undefined}
    >
      {/* Full-height sculpted rock pillar & intertwining banyan roots */}
      <svg
        viewBox="0 0 240 1000"
        className="absolute inset-0 h-full w-full"
        preserveAspectRatio="none"
      >
        <path
          d="M0,0 L118,0 C74,160 146,320 96,490 C152,660 82,830 132,1000 L0,1000 Z"
          fill="#3E1C09"
          opacity="0.86"
        />
        <path
          d="M0,60 C66,190 36,380 78,560 C34,720 62,860 0,980 Z"
          fill="#2B1205"
          opacity="0.72"
        />
        <g stroke="#6A3516" strokeWidth="14" fill="none" strokeLinecap="round">
          <path d="M24,40 C98,190 42,370 76,550 C40,730 88,870 36,980" />
          <path d="M84,30 C138,140 165,240 198,330" />
        </g>
        <g stroke="#B56A35" strokeWidth="4.5" fill="none" strokeLinecap="round" opacity="0.85">
          <path d="M24,40 C98,190 42,370 76,550 C40,730 88,870 36,980" />
          <path d="M84,30 C138,140 165,240 198,330" />
        </g>
      </svg>

      {/* Upper Crystal Cluster + Hanging Warm Lantern (Fixed 1:1 Aspect Ratio!) */}
      <svg
        width="170"
        height="160"
        viewBox="0 0 170 160"
        className="absolute left-2 top-[19%]"
      >
        <defs>
          <radialGradient id={haloId} cx="50%" cy="50%" r="50%">
            <stop offset="0%" stopColor="#FFF59D" stopOpacity="0.9" />
            <stop offset="48%" stopColor="#FFB74D" stopOpacity="0.35" />
            <stop offset="100%" stopColor="#FFB74D" stopOpacity="0" />
          </radialGradient>
          <linearGradient id={cyanId} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#C4FCFF" />
            <stop offset="55%" stopColor="#3BE0E6" />
            <stop offset="100%" stopColor="#0E8DA8" />
          </linearGradient>
          <linearGradient id={pinkId} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#FFD8EB" />
            <stop offset="55%" stopColor="#FF75B5" />
            <stop offset="100%" stopColor="#B8296B" />
          </linearGradient>
          <linearGradient id={violetId} x1="0%" y1="0%" x2="100%" y2="100%">
            <stop offset="0%" stopColor="#F0E4FF" />
            <stop offset="55%" stopColor="#B482FF" />
            <stop offset="100%" stopColor="#6936B5" />
          </linearGradient>
        </defs>
        <line x1="118" y1="0" x2="118" y2="38" stroke="#4D240B" strokeWidth="2.5" />
        <circle cx="118" cy="50" r="36" fill={`url(#${haloId})`} />
        <ellipse cx="118" cy="50" rx="10" ry="13" fill="#FFE566" stroke="#7D491B" strokeWidth="2" />

        <g className="pk-anim-crystal" transform="translate(18, 66)">
          <polygon points="0,72 22,0 44,74" fill={`url(#${isRight ? violetId : cyanId})`} />
          <polygon points="28,76 54,18 70,78" fill={`url(#${pinkId})`} />
          <polygon points="-12,76 4,28 18,78" fill="#FFE055" />
        </g>
      </svg>

      {/* Mid Cavern Cozy Hobbit-Burrow Arched Wooden Door & Glowing Round Window! */}
      <svg
        width="160"
        height="150"
        viewBox="0 0 160 150"
        className="absolute left-1 top-[53%]"
      >
        <circle cx="68" cy="64" r="46" fill={`url(#${haloId})`} />
        <path d="M8,132 C14,46 116,46 122,132 Z" fill="#84491F" stroke="#3B1B08" strokeWidth="4" />
        <path d="M38,132 C38,80 92,80 92,132 Z" fill="#C47939" stroke="#4D240B" strokeWidth="3" />
        <circle cx="80" cy="108" r="3.8" fill="#FFD83D" />
        <circle cx="26" cy="92" r="11.5" fill="#FFE885" stroke="#4D240B" strokeWidth="2.5" />
        <line x1="26" y1="81" x2="26" y2="103" stroke="#7D451D" strokeWidth="2" />
        <line x1="15" y1="92" x2="37" y2="92" stroke="#7D451D" strokeWidth="2" />
      </svg>

      {/* Lower Cavern Bioluminescent Pastel Mushrooms & Crystal Cluster */}
      <svg
        width="150"
        height="130"
        viewBox="0 0 150 130"
        className="absolute left-3 top-[78%]"
      >
        <circle cx="56" cy="64" r="38" fill={`url(#${haloId})`} />
        <g transform="translate(46, 68)">
          <rect x="-7" y="0" width="14" height="28" rx="6" fill="#FFF3D6" />
          <path d="M-28,5 C-28,-22 28,-22 28,5 Z" fill={isRight ? "#4DE3E8" : "#FF7AA8"} />
          <circle cx="-10" cy="-6" r="3.8" fill="#FFFFFF" />
          <circle cx="9" cy="-8" r="4.2" fill="#FFFFFF" />
        </g>
        <g transform="translate(88, 80) scale(0.72)">
          <rect x="-7" y="0" width="14" height="26" rx="6" fill="#FFF3D6" />
          <path d="M-24,4 C-24,-18 24,-18 24,4 Z" fill="#FFD83D" />
          <circle cx="-7" cy="-5" r="3.5" fill="#FFFFFF" />
          <circle cx="8" cy="-6" r="3.5" fill="#FFFFFF" />
        </g>
      </svg>
    </div>
  );
}

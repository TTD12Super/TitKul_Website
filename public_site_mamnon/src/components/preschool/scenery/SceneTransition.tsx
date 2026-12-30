import React from "react";

export type TransitionVariant =
  | "sky-clouds"
  | "clouds-to-meadow"
  | "meadow-hills"
  | "meadow-to-forest"
  | "forest-to-underground"
  | "underground-roots"
  | "underground-to-village";

/**
 * Section 5.1 — Seamless Multi-Layer Storybook Transitions connecting
 * Sky → Meadow → Enchanted Forest → Magical Crystal Underground without rectangular seams!
 */
export function SceneTransition({ variant }: { variant: TransitionVariant }) {
  switch (variant) {
    case "sky-clouds":
      return (
        <div className="relative z-10 -my-7 sm:-my-10 pointer-events-none select-none overflow-hidden" aria-hidden="true">
          <svg viewBox="0 0 1440 130" className="w-full h-16 sm:h-24 md:h-28 block" preserveAspectRatio="none">
            <path
              d="M0,78 C95,28 210,32 290,72 C360,24 495,20 580,68 C670,18 810,22 900,70 C990,26 1125,24 1215,68 C1295,32 1385,38 1440,68 L1440,130 L0,130 Z"
              fill="#E6F8FF"
            />
            <path
              d="M0,96 C120,52 250,58 355,92 C455,44 600,48 710,92 C825,46 975,50 1080,92 C1190,52 1330,54 1440,88 L1440,130 L0,130 Z"
              fill="#FFFFFF"
            />
          </svg>
        </div>
      );

    case "clouds-to-meadow":
      return (
        <div className="relative z-10 -my-8 sm:-my-11 pointer-events-none select-none overflow-hidden" aria-hidden="true">
          <svg viewBox="0 0 1440 165" className="w-full h-22 sm:h-32 md:h-36 block" preserveAspectRatio="none">
            {/* Soft distant pastel hill */}
            <path d="M0,92 Q360,24 740,78 T1440,64 L1440,165 L0,165 Z" fill="#B5EA7D" />
            {/* Main lush green kindergarten hill */}
            <path d="M0,118 Q340,56 720,104 T1440,88 L1440,165 L0,165 Z" fill="#8BD450" />
            {/* Cute white wooden picket fence segments on left & right */}
            <g fill="#FFFDF5" stroke="#8C5A2B" strokeWidth="1.8">
              {[48, 76, 104, 132, 160, 1250, 1278, 1306, 1334, 1362].map((x) => (
                <path key={x} d={`M${x},126 L${x},92 L${x + 8},83 L${x + 16},92 L${x + 16},126 Z`} />
              ))}
              <rect x="42" y="102" width="140" height="6" rx="3" />
              <rect x="1244" y="98" width="140" height="6" rx="3" />
            </g>
            {/* Cheerful daisies & tulips along the hill crest */}
            {[230, 410, 620, 890, 1110].map((cx, idx) => (
              <g key={cx} transform={`translate(${cx}, ${idx % 2 === 0 ? 105 : 114})`}>
                <circle cx="0" cy="0" r="8" fill={idx % 2 === 0 ? "#FF81B5" : "#FFFDF6"} />
                <circle cx="0" cy="0" r="4" fill="#FFD83D" />
              </g>
            ))}
          </svg>
        </div>
      );

    case "meadow-hills":
      return (
        <div className="relative z-10 -my-7 sm:-my-9 pointer-events-none select-none overflow-hidden" aria-hidden="true">
          <svg viewBox="0 0 1440 130" className="w-full h-16 sm:h-24 block" preserveAspectRatio="none">
            <path d="M0,66 C280,14 540,108 840,58 C1080,18 1280,74 1440,46 L1440,130 L0,130 Z" fill="#9BE061" />
            <path d="M0,92 C320,48 640,116 980,76 C1180,52 1340,86 1440,74 L1440,130 L0,130 Z" fill="#7CC843" />
            {[160, 520, 860, 1240].map((x, i) => (
              <ellipse key={x} cx={x} cy={98 + (i % 2) * 8} rx="22" ry="8" fill="#F2DFB6" stroke="#B6935B" strokeWidth="2" />
            ))}
          </svg>
        </div>
      );

    case "meadow-to-forest":
      return (
        <div className="relative z-10 -my-8 sm:-my-10 pointer-events-none select-none overflow-hidden" aria-hidden="true">
          <svg viewBox="0 0 1440 150" className="w-full h-20 sm:h-28 block" preserveAspectRatio="none">
            <path d="M0,74 C240,26 520,98 780,62 C1040,26 1260,84 1440,52 L1440,150 L0,150 Z" fill="#63AB3E" />
            <path d="M0,104 C310,68 620,124 940,88 C1160,64 1320,98 1440,86 L1440,150 L0,150 Z" fill="#498A32" />
            {/* Cute spotted storybook mushrooms */}
            {[190, 1210].map((mx) => (
              <g key={mx} transform={`translate(${mx}, 96)`}>
                <rect x="-6" y="0" width="12" height="18" rx="5" fill="#FFF4D8" />
                <path d="M-20,3 C-20,-15 20,-15 20,3 Z" fill="#FF6868" />
                <circle cx="-7" cy="-5" r="2.8" fill="#FFFFFF" />
                <circle cx="6" cy="-6" r="3.2" fill="#FFFFFF" />
              </g>
            ))}
          </svg>
        </div>
      );

    case "forest-to-underground":
      /* SIGNATURE TRANSITION: Surface grass & tree roots diving down into glowing crystal underground! */
      return (
        <div className="relative z-10 -my-9 sm:-my-12 pointer-events-none select-none overflow-hidden" aria-hidden="true">
          <svg viewBox="0 0 1440 210" className="w-full h-28 sm:h-40 md:h-44 block" preserveAspectRatio="none">
            {/* Top mossy forest turf */}
            <path d="M0,26 Q240,4 480,28 T960,24 T1440,28 L1440,82 L0,82 Z" fill="#5CA43B" />
            {/* Topsoil amber ribbon */}
            <path d="M0,56 Q180,38 360,60 T720,54 T1080,62 T1440,52 L1440,136 L0,136 Z" fill="#B86B35" />
            {/* Warm cinnamon underground cavern ceiling */}
            <path d="M0,92 Q220,70 440,98 T880,88 T1440,96 L1440,210 L0,210 Z" fill="#8F4C22" />
            {/* Intertwining ancient tree roots diving from forest into underground */}
            <g fill="none" stroke="#6B3715" strokeWidth="14" strokeLinecap="round">
              <path d="M120,24 C150,86 90,138 42,194" />
              <path d="M145,28 C195,96 245,135 290,182" />
              <path d="M720,28 C705,82 745,126 715,176" />
              <path d="M1310,24 C1270,92 1335,142 1392,196" />
              <path d="M1285,30 C1230,96 1185,132 1140,178" />
            </g>
            <g fill="none" stroke="#A65E2C" strokeWidth="6" strokeLinecap="round">
              <path d="M120,24 C150,86 90,138 42,194" />
              <path d="M145,28 C195,96 245,135 290,182" />
              <path d="M1310,24 C1270,92 1335,142 1392,196" />
            </g>
            {/* Glowing pastel crystals & mushrooms embedded in the earth transition */}
            <polygon points="355,152 368,114 382,152" fill="#4DE3E8" opacity="0.95" />
            <polygon points="376,156 392,126 402,156" fill="#FF8EC6" opacity="0.92" />
            <polygon points="1040,154 1054,116 1068,154" fill="#FFE055" opacity="0.95" />
            <polygon points="1062,158 1078,124 1090,158" fill="#C59BFF" opacity="0.92" />
            {/* Tiny glowing sparkles */}
            {[260, 480, 650, 830, 980, 1190].map((sx, idx) => (
              <circle key={sx} cx={sx} cy={128 + (idx % 3) * 18} r="4.5" fill="#FFE885" />
            ))}
          </svg>
        </div>
      );

    case "underground-roots":
      return (
        <div className="relative z-10 -my-7 sm:-my-9 pointer-events-none select-none overflow-hidden" aria-hidden="true">
          <svg viewBox="0 0 1440 130" className="w-full h-16 sm:h-24 block" preserveAspectRatio="none">
            <path d="M0,62 C260,20 520,96 760,54 C1020,14 1240,84 1440,48 L1440,130 L0,130 Z" fill="#9A5427" />
            <path d="M0,88 C320,52 640,114 960,76 C1180,50 1330,86 1440,72 L1440,130 L0,130 Z" fill="#7A3E1A" />
            {[220, 720, 1220].map((lx, i) => (
              <g key={lx} transform={`translate(${lx}, 68)`}>
                <polygon
                  points="0,-22 12,8 -12,8"
                  fill={i === 0 ? "#4DE3E8" : i === 1 ? "#FFE055" : "#FF8EC6"}
                />
                <circle cx="0" cy="-26" r="3.5" fill="#FFF6C4" />
              </g>
            ))}
          </svg>
        </div>
      );

    case "underground-to-village":
      return (
        <div className="relative z-10 -my-7 sm:-my-10 pointer-events-none select-none overflow-hidden" aria-hidden="true">
          <svg viewBox="0 0 1440 140" className="w-full h-18 sm:h-26 block" preserveAspectRatio="none">
            <path d="M0,68 Q360,18 720,66 T1440,56 L1440,140 L0,140 Z" fill="#7C3F1C" />
            <path d="M0,96 Q360,54 720,94 T1440,84 L1440,140 L0,140 Z" fill="#5E2E12" />
            {[150, 420, 690, 990, 1280].map((fx, i) => (
              <circle
                key={fx}
                cx={fx}
                cy={82 + (i % 2) * 14}
                r="5"
                fill={i % 2 === 0 ? "#FFE055" : "#4DE3E8"}
              />
            ))}
          </svg>
        </div>
      );
  }
}

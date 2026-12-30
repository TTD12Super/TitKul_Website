import React from "react";
import { MASCOT_REGISTRY, type MascotId } from "@/preschool/mascotRegistry";

export interface AnimatedMascotProps {
  id: MascotId;
  size?: number;
  className?: string;
  flip?: boolean;
  label?: string;
}

/**
 * Hand-crafted Children's Picture-Book SVG Mascots harmonized with the watercolor
 * & paper-cut background illustrations (warm outlines, soft fur highlights, rosy cheeks,
 * expressive blinking eyes, waving paws, and storybook props).
 */
export function AnimatedMascot({
  id,
  size = 116,
  className = "",
  flip = false,
  label,
}: AnimatedMascotProps) {
  const meta = MASCOT_REGISTRY[id];
  const ariaLabel = label ?? meta.nameVi;

  if (meta.customImageSrc) {
    return (
      <span
        className={`inline-block select-none pk-anim-mascot ${className}`}
        style={{ width: size, height: size, transform: flip ? "scaleX(-1)" : undefined }}
        role={label ? "img" : undefined}
        aria-label={label ? ariaLabel : undefined}
        aria-hidden={label ? undefined : true}
      >
        <img
          src={meta.customImageSrc}
          alt={label ? ariaLabel : ""}
          width={size}
          height={size}
          className="w-full h-full object-contain"
          loading="lazy"
        />
      </span>
    );
  }

  return (
    <span
      className={`inline-flex items-center justify-center select-none pk-anim-mascot ${className}`}
      style={{ width: size, height: size }}
      role={label ? "img" : undefined}
      aria-label={label ? ariaLabel : undefined}
      aria-hidden={label ? undefined : true}
    >
      <svg
        viewBox="0 0 140 140"
        width={size}
        height={size}
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        style={{
          transform: flip ? "scaleX(-1)" : undefined,
          filter: "drop-shadow(0 8px 14px rgba(24, 59, 86, 0.18))",
          overflow: "visible",
        }}
      >
        {renderMascotSvg(id)}
      </svg>
    </span>
  );
}

function renderMascotSvg(id: MascotId): React.ReactNode {
  switch (id) {
    case "bear":
      return (
        <g>
          {/* Ears */}
          <circle cx="38" cy="34" r="16" fill="#C97E3D" stroke="#5E3517" strokeWidth="3" />
          <circle cx="38" cy="34" r="8.5" fill="#F9C99A" />
          <circle cx="102" cy="34" r="16" fill="#C97E3D" stroke="#5E3517" strokeWidth="3" />
          <circle cx="102" cy="34" r="8.5" fill="#F9C99A" />
          {/* Body */}
          <ellipse cx="70" cy="103" rx="34" ry="28" fill="#D48946" stroke="#5E3517" strokeWidth="3" />
          <ellipse cx="70" cy="106" rx="20" ry="18" fill="#FCE1B9" />
          {/* Left resting arm */}
          <ellipse cx="36" cy="98" rx="11" ry="16" transform="rotate(22 36 98)" fill="#C97E3D" stroke="#5E3517" strokeWidth="3" />
          {/* Right waving arm */}
          <g className="pk-anim-wave">
            <ellipse cx="108" cy="84" rx="11" ry="18" transform="rotate(-32 108 84)" fill="#D48946" stroke="#5E3517" strokeWidth="3" />
            <circle cx="114" cy="74" r="4.5" fill="#FCE1B9" />
          </g>
          {/* Feet */}
          <ellipse cx="52" cy="128" rx="13" ry="9" fill="#BA6F31" stroke="#5E3517" strokeWidth="3" />
          <ellipse cx="88" cy="128" rx="13" ry="9" fill="#BA6F31" stroke="#5E3517" strokeWidth="3" />
          {/* Cheerful scarf */}
          <path d="M43 82 Q70 94 97 82 L93 92 Q70 102 47 92 Z" fill="#209CEE" stroke="#183B56" strokeWidth="2.5" />
          <path d="M78 89 L88 110 L76 109 Z" fill="#FFD83D" stroke="#183B56" strokeWidth="2.2" />
          {/* Head */}
          <circle cx="70" cy="56" r="33" fill="#DF9652" stroke="#5E3517" strokeWidth="3" />
          {/* Muzzle */}
          <ellipse cx="70" cy="64" rx="16" ry="12" fill="#FFF1D6" />
          <ellipse cx="70" cy="59" rx="6" ry="4.3" fill="#5E3517" />
          <path d="M63 66 Q70 73 77 66" stroke="#5E3517" strokeWidth="2.8" strokeLinecap="round" />
          {/* Rosy cheeks */}
          <ellipse cx="47" cy="62" rx="6.5" ry="4" fill="#FF89A6" opacity="0.7" />
          <ellipse cx="93" cy="62" rx="6.5" ry="4" fill="#FF89A6" opacity="0.7" />
          {/* Eyes */}
          <g className="pk-anim-blink">
            <circle cx="55" cy="51" r="4.5" fill="#2B180A" />
            <circle cx="53.5" cy="49.5" r="1.6" fill="#FFFFFF" />
            <circle cx="85" cy="51" r="4.5" fill="#2B180A" />
            <circle cx="83.5" cy="49.5" r="1.6" fill="#FFFFFF" />
          </g>
        </g>
      );

    case "rabbit":
      return (
        <g>
          {/* Long bunny ears */}
          <g className="pk-anim-ear">
            <ellipse cx="53" cy="28" rx="10" ry="25" transform="rotate(-10 53 28)" fill="#FFFDF9" stroke="#5D4B66" strokeWidth="3" />
            <ellipse cx="53" cy="29" rx="5" ry="16" transform="rotate(-10 53 29)" fill="#FFB3CE" />
          </g>
          <g className="pk-anim-ear">
            <ellipse cx="87" cy="28" rx="10" ry="25" transform="rotate(12 87 28)" fill="#FFFDF9" stroke="#5D4B66" strokeWidth="3" />
            <ellipse cx="87" cy="29" rx="5" ry="16" transform="rotate(12 87 29)" fill="#FFB3CE" />
          </g>
          {/* Body in pastel mint overall */}
          <ellipse cx="70" cy="105" rx="29" ry="25" fill="#FFFDF9" stroke="#5D4B66" strokeWidth="3" />
          <path d="M46 100 Q70 112 94 100 L91 124 Q70 131 49 124 Z" fill="#65D5FF" stroke="#183B56" strokeWidth="2.6" />
          <circle cx="59" cy="107" r="3" fill="#FFD83D" />
          <circle cx="81" cy="107" r="3" fill="#FFD83D" />
          {/* Arms + Magic Star Wand */}
          <ellipse cx="41" cy="98" rx="9" ry="14" transform="rotate(24 41 98)" fill="#FFFDF9" stroke="#5D4B66" strokeWidth="3" />
          <g className="pk-anim-wave">
            <line x1="103" y1="92" x2="122" y2="62" stroke="#D48946" strokeWidth="3.5" strokeLinecap="round" />
            <path d="M123 50 L126 57 L134 58 L128 63 L130 70 L123 66 L116 70 L118 63 L112 58 L120 57 Z" fill="#FFD83D" stroke="#B85200" strokeWidth="2" />
            <ellipse cx="100" cy="94" rx="9" ry="14" transform="rotate(-28 100 94)" fill="#FFFDF9" stroke="#5D4B66" strokeWidth="3" />
          </g>
          {/* Head */}
          <circle cx="70" cy="64" r="29" fill="#FFFDF9" stroke="#5D4B66" strokeWidth="3" />
          <ellipse cx="49" cy="69" rx="6" ry="3.8" fill="#FF92B8" opacity="0.72" />
          <ellipse cx="91" cy="69" rx="6" ry="3.8" fill="#FF92B8" opacity="0.72" />
          <polygon points="70,65 66,61 74,61" fill="#FF7AA8" />
          <path d="M64 70 Q70 76 76 70" stroke="#5D4B66" strokeWidth="2.6" strokeLinecap="round" />
          <g className="pk-anim-blink">
            <circle cx="56" cy="59" r="4.4" fill="#2F2338" />
            <circle cx="54.5" cy="57.5" r="1.5" fill="#FFFFFF" />
            <circle cx="84" cy="59" r="4.4" fill="#2F2338" />
            <circle cx="82.5" cy="57.5" r="1.5" fill="#FFFFFF" />
          </g>
        </g>
      );

    case "giraffe":
      return (
        <g>
          {/* Ossicones (horns) & ears */}
          <line x1="58" y1="26" x2="54" y2="12" stroke="#7A451D" strokeWidth="3.5" strokeLinecap="round" />
          <circle cx="53" cy="11" r="5" fill="#BA6828" stroke="#7A451D" strokeWidth="2.5" />
          <line x1="82" y1="26" x2="86" y2="12" stroke="#7A451D" strokeWidth="3.5" strokeLinecap="round" />
          <circle cx="87" cy="11" r="5" fill="#BA6828" stroke="#7A451D" strokeWidth="2.5" />
          <ellipse cx="42" cy="36" rx="9" ry="5" transform="rotate(-22 42 36)" fill="#FFD45B" stroke="#7A451D" strokeWidth="2.6" />
          <ellipse cx="98" cy="36" rx="9" ry="5" transform="rotate(22 98 36)" fill="#FFD45B" stroke="#7A451D" strokeWidth="2.6" />
          {/* Long spotted neck & body */}
          <path d="M57 64 L52 122 L88 122 L83 64 Z" fill="#FFD45B" stroke="#7A451D" strokeWidth="3" strokeLinejoin="round" />
          <circle cx="64" cy="86" r="5.5" fill="#C9742C" />
          <circle cx="77" cy="100" r="6.5" fill="#C9742C" />
          <circle cx="61" cy="111" r="4.8" fill="#C9742C" />
          {/* Head */}
          <ellipse cx="70" cy="44" rx="26" ry="22" fill="#FFE074" stroke="#7A451D" strokeWidth="3" />
          <ellipse cx="70" cy="52" rx="18" ry="11" fill="#FFF2C2" />
          <circle cx="63" cy="49" r="2.2" fill="#7A451D" />
          <circle cx="77" cy="49" r="2.2" fill="#7A451D" />
          <path d="M62 56 Q70 62 78 56" stroke="#7A451D" strokeWidth="2.6" strokeLinecap="round" />
          <ellipse cx="49" cy="49" rx="5" ry="3.2" fill="#FF8AA8" opacity="0.7" />
          <ellipse cx="91" cy="49" rx="5" ry="3.2" fill="#FF8AA8" opacity="0.7" />
          <g className="pk-anim-blink">
            <circle cx="57" cy="39" r="4.2" fill="#2B180A" />
            <circle cx="55.6" cy="37.6" r="1.4" fill="#FFFFFF" />
            <circle cx="83" cy="39" r="4.2" fill="#2B180A" />
            <circle cx="81.6" cy="37.6" r="1.4" fill="#FFFFFF" />
          </g>
        </g>
      );

    case "squirrel":
      return (
        <g>
          {/* Giant fluffy curled tail */}
          <path
            d="M95 114 C132 112, 136 52, 104 48 C88 46, 86 68, 98 74 C106 78, 100 94, 88 96"
            fill="#E07C34"
            stroke="#5D2E0E"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <circle cx="111" cy="64" r="9" fill="#F7B379" opacity="0.65" />
          {/* Ears */}
          <polygon points="44,34 38,16 56,26" fill="#D9722B" stroke="#5D2E0E" strokeWidth="2.8" strokeLinejoin="round" />
          <polygon points="84,34 90,16 72,26" fill="#D9722B" stroke="#5D2E0E" strokeWidth="2.8" strokeLinejoin="round" />
          {/* Body */}
          <ellipse cx="64" cy="102" rx="26" ry="24" fill="#E07C34" stroke="#5D2E0E" strokeWidth="3" />
          <ellipse cx="64" cy="104" rx="15" ry="16" fill="#FFE6C2" />
          {/* Head */}
          <circle cx="64" cy="56" r="26" fill="#EA883E" stroke="#5D2E0E" strokeWidth="3" />
          <ellipse cx="64" cy="63" rx="13" ry="9" fill="#FFF0D6" />
          <circle cx="64" cy="59" r="4" fill="#5D2E0E" />
          <path d="M58 66 Q64 71 70 66" stroke="#5D2E0E" strokeWidth="2.5" strokeLinecap="round" />
          <g className="pk-anim-blink">
            <circle cx="52" cy="51" r="4.2" fill="#2B1608" />
            <circle cx="50.8" cy="49.7" r="1.4" fill="#FFFFFF" />
            <circle cx="76" cy="51" r="4.2" fill="#2B1608" />
            <circle cx="74.8" cy="49.7" r="1.4" fill="#FFFFFF" />
          </g>
          {/* Open Storybook held in paws */}
          <path d="M36 96 L64 102 L64 124 L36 118 Z" fill="#FFFDF5" stroke="#183B56" strokeWidth="2.6" strokeLinejoin="round" />
          <path d="M92 96 L64 102 L64 124 L92 118 Z" fill="#FFE799" stroke="#183B56" strokeWidth="2.6" strokeLinejoin="round" />
          <path d="M34 118 L64 125 L94 118" stroke="#D94686" strokeWidth="4" strokeLinecap="round" />
        </g>
      );

    case "owl":
      return (
        <g>
          {/* Body */}
          <ellipse cx="70" cy="86" rx="36" ry="38" fill="#8B63C7" stroke="#3B235E" strokeWidth="3" />
          {/* Belly feather scallops */}
          <ellipse cx="70" cy="96" rx="23" ry="24" fill="#FFF4D9" />
          <path d="M56 88 Q61 94 66 88 M74 88 Q79 94 84 88 M62 100 Q67 106 72 100 M72 100 Q77 106 82 100" stroke="#B693E3" strokeWidth="2.4" strokeLinecap="round" />
          {/* Wings */}
          <ellipse cx="34" cy="88" rx="11" ry="22" transform="rotate(14 34 88)" fill="#734BB0" stroke="#3B235E" strokeWidth="3" />
          <g className="pk-anim-wave">
            <ellipse cx="106" cy="84" rx="11" ry="22" transform="rotate(-22 106 84)" fill="#734BB0" stroke="#3B235E" strokeWidth="3" />
          </g>
          {/* Cute scholar cap */}
          <polygon points="70,14 34,28 70,40 106,28" fill="#183B56" stroke="#0F2538" strokeWidth="2.5" strokeLinejoin="round" />
          <line x1="98" y1="30" x2="104" y2="46" stroke="#FFD83D" strokeWidth="3" strokeLinecap="round" />
          <circle cx="104" cy="48" r="4" fill="#FFD83D" />
          {/* Big Owl Spectacles & Blinking Eyes */}
          <circle cx="53" cy="58" r="16" fill="#FFFFFF" stroke="#FFD83D" strokeWidth="4" />
          <circle cx="87" cy="58" r="16" fill="#FFFFFF" stroke="#FFD83D" strokeWidth="4" />
          <line x1="69" y1="58" x2="71" y2="58" stroke="#FFD83D" strokeWidth="4" />
          <g className="pk-anim-blink">
            <circle cx="54" cy="58" r="6.5" fill="#183B56" />
            <circle cx="52" cy="55.5" r="2.2" fill="#FFFFFF" />
            <circle cx="86" cy="58" r="6.5" fill="#183B56" />
            <circle cx="84" cy="55.5" r="2.2" fill="#FFFFFF" />
          </g>
          {/* Beak & feet */}
          <polygon points="70,71 63,62 77,62" fill="#FF9B35" stroke="#7A3E00" strokeWidth="2.2" strokeLinejoin="round" />
          <ellipse cx="56" cy="124" rx="10" ry="5.5" fill="#FF9B35" stroke="#7A3E00" strokeWidth="2.4" />
          <ellipse cx="84" cy="124" rx="10" ry="5.5" fill="#FF9B35" stroke="#7A3E00" strokeWidth="2.4" />
        </g>
      );

    case "mole":
      return (
        <g>
          {/* Cozy underground burrow mound */}
          <ellipse cx="70" cy="122" rx="48" ry="12" fill="#B96530" stroke="#5E2F11" strokeWidth="2.8" />
          {/* Velvet-brown Mole body */}
          <path d="M38 118 C38 66, 102 66, 102 118 Z" fill="#6E4B3A" stroke="#362016" strokeWidth="3" />
          <ellipse cx="70" cy="104" rx="20" ry="16" fill="#E8C8B0" />
          {/* Explorer Hardhat / Goggles */}
          <path d="M40 58 C42 32, 98 32, 100 58 Z" fill="#FFD83D" stroke="#7D491B" strokeWidth="3" />
          <circle cx="70" cy="44" r="7" fill="#4DE3E8" stroke="#183B56" strokeWidth="2.5" className="pk-anim-crystal" />
          {/* Head & pink star nose */}
          <ellipse cx="70" cy="72" rx="29" ry="22" fill="#7D5642" stroke="#362016" strokeWidth="3" />
          <ellipse cx="70" cy="77" rx="14" ry="10" fill="#F7DEC9" />
          <ellipse cx="70" cy="74" rx="6.5" ry="4.8" fill="#FF7AA8" stroke="#8F2D52" strokeWidth="2" />
          <path d="M63 82 Q70 87 77 82" stroke="#362016" strokeWidth="2.5" strokeLinecap="round" />
          <g className="pk-anim-blink">
            <circle cx="55" cy="67" r="4" fill="#1F120C" />
            <circle cx="54" cy="65.8" r="1.4" fill="#FFFFFF" />
            <circle cx="85" cy="67" r="4" fill="#1F120C" />
            <circle cx="84" cy="65.8" r="1.4" fill="#FFFFFF" />
          </g>
          {/* Glowing Crystal Lantern held in paw */}
          <g className="pk-anim-wave">
            <ellipse cx="106" cy="96" rx="9" ry="7" fill="#F7DEC9" stroke="#362016" strokeWidth="2.5" />
            <line x1="112" y1="94" x2="122" y2="94" stroke="#5E2F11" strokeWidth="3" strokeLinecap="round" />
            <polygon points="122,98 115,112 122,123 129,112" fill="#4DE3E8" stroke="#183B56" strokeWidth="2.2" className="pk-anim-crystal" />
          </g>
          <ellipse cx="36" cy="102" rx="9" ry="7" fill="#F7DEC9" stroke="#362016" strokeWidth="2.5" />
        </g>
      );

    case "worm":
      return (
        <g className="pk-anim-worm">
          <ellipse cx="70" cy="118" rx="38" ry="10" fill="#A85928" stroke="#5A2B0E" strokeWidth="2.5" />
          {/* Segmented rosy smiling earthworm */}
          <path
            d="M46 116 C42 94, 54 78, 62 62 C68 48, 86 48, 88 64 C90 80, 78 96, 82 116 Z"
            fill="#FF94B8"
            stroke="#8C2F52"
            strokeWidth="3"
          />
          <path d="M49 98 Q66 104 81 97 M54 82 Q69 88 85 81" stroke="#FFBCD4" strokeWidth="3" strokeLinecap="round" />
          {/* Leaf Sprout Hat */}
          <path d="M74 48 Q76 32 92 30 Q86 46 74 48 Z" fill="#8BD450" stroke="#246B35" strokeWidth="2.5" />
          <path d="M74 48 Q68 34 54 34 Q60 48 74 48 Z" fill="#40B96C" stroke="#246B35" strokeWidth="2.5" />
          <circle cx="67" cy="60" r="3.4" fill="#2F1521" />
          <circle cx="81" cy="60" r="3.4" fill="#2F1521" />
          <path d="M68 68 Q74 74 80 68" stroke="#8C2F52" strokeWidth="2.6" strokeLinecap="round" />
        </g>
      );

    case "ant":
      return (
        <g className="pk-anim-ant">
          {/* Cute cheerful underground ant carrying a glowing golden star-berry */}
          <ellipse cx="36" cy="96" rx="16" ry="13" fill="#C95B2B" stroke="#4F1E09" strokeWidth="2.8" />
          <ellipse cx="64" cy="92" rx="13" ry="11" fill="#D96A38" stroke="#4F1E09" strokeWidth="2.8" />
          <circle cx="92" cy="78" r="18" fill="#E87A46" stroke="#4F1E09" strokeWidth="2.8" />
          {/* Antennae */}
          <path d="M88 60 Q84 42 74 40" stroke="#4F1E09" strokeWidth="2.6" strokeLinecap="round" />
          <circle cx="73" cy="40" r="3.5" fill="#FFD83D" />
          <path d="M98 60 Q106 42 116 42" stroke="#4F1E09" strokeWidth="2.6" strokeLinecap="round" />
          <circle cx="117" cy="42" r="3.5" fill="#FFD83D" />
          {/* Smiling face */}
          <circle cx="88" cy="75" r="3.5" fill="#291005" />
          <circle cx="101" cy="75" r="3.5" fill="#291005" />
          <path d="M89 84 Q95 89 101 84" stroke="#4F1E09" strokeWidth="2.5" strokeLinecap="round" />
          {/* Legs */}
          <path d="M36 108 L28 122 M58 102 L54 122 M70 102 L74 122" stroke="#4F1E09" strokeWidth="3" strokeLinecap="round" />
          {/* Glowing crystal berry on back */}
          <circle cx="52" cy="68" r="12" fill="#FFE055" stroke="#B85200" strokeWidth="2.5" className="pk-anim-crystal" />
        </g>
      );

    case "elephant":
      return (
        <g>
          {/* Big floppy ears */}
          <ellipse cx="30" cy="62" rx="20" ry="26" transform="rotate(-12 30 62)" fill="#7AC8F8" stroke="#183B56" strokeWidth="3" />
          <ellipse cx="31" cy="64" rx="12" ry="17" transform="rotate(-12 31 64)" fill="#FFC2D9" />
          <ellipse cx="110" cy="62" rx="20" ry="26" transform="rotate(12 110 62)" fill="#7AC8F8" stroke="#183B56" strokeWidth="3" />
          <ellipse cx="109" cy="64" rx="12" ry="17" transform="rotate(12 109 64)" fill="#FFC2D9" />
          {/* Body */}
          <ellipse cx="70" cy="104" rx="30" ry="24" fill="#8BD3FF" stroke="#183B56" strokeWidth="3" />
          {/* Head */}
          <circle cx="70" cy="60" r="28" fill="#96DAFF" stroke="#183B56" strokeWidth="3" />
          {/* Cheerful waving trunk */}
          <path
            d="M68 66 C68 86, 94 92, 98 74 C100 66, 92 64, 90 70"
            fill="#96DAFF"
            stroke="#183B56"
            strokeWidth="3"
            strokeLinecap="round"
          />
          <g className="pk-anim-blink">
            <circle cx="56" cy="54" r="4.2" fill="#183B56" />
            <circle cx="54.7" cy="52.6" r="1.5" fill="#FFFFFF" />
            <circle cx="84" cy="54" r="4.2" fill="#183B56" />
            <circle cx="82.7" cy="52.6" r="1.5" fill="#FFFFFF" />
          </g>
          <ellipse cx="48" cy="63" rx="5.5" ry="3.4" fill="#FF89B0" opacity="0.7" />
          {/* Heart-sealed envelope held at tummy */}
          <rect x="48" y="96" width="38" height="25" rx="5" fill="#FFFDF6" stroke="#183B56" strokeWidth="2.5" />
          <path d="M49 98 L67 111 L85 98" stroke="#209CEE" strokeWidth="2.4" strokeLinecap="round" />
          <circle cx="67" cy="109" r="4.5" fill="#FF6868" />
        </g>
      );

    case "cat":
      return (
        <g>
          {/* Tail */}
          <path d="M96 112 C122 108, 124 78, 108 76" stroke="#F59B3D" strokeWidth="10" strokeLinecap="round" />
          <path d="M96 112 C122 108, 124 78, 108 76" stroke="#6B3710" strokeWidth="3" strokeLinecap="round" />
          {/* Ears */}
          <polygon points="44,44 38,18 60,34" fill="#FFA94D" stroke="#6B3710" strokeWidth="3" strokeLinejoin="round" />
          <polygon points="45,40 42,24 56,34" fill="#FFB8CE" />
          <polygon points="96,44 102,18 80,34" fill="#FFA94D" stroke="#6B3710" strokeWidth="3" strokeLinejoin="round" />
          <polygon points="95,40 98,24 84,34" fill="#FFB8CE" />
          {/* Body */}
          <ellipse cx="70" cy="104" rx="27" ry="23" fill="#FFA94D" stroke="#6B3710" strokeWidth="3" />
          <ellipse cx="70" cy="107" rx="16" ry="15" fill="#FFF2D9" />
          {/* Waving paw */}
          <g className="pk-anim-wave">
            <ellipse cx="103" cy="88" rx="9" ry="15" transform="rotate(-30 103 88)" fill="#FFA94D" stroke="#6B3710" strokeWidth="3" />
            <circle cx="108" cy="80" r="4" fill="#FFF2D9" />
          </g>
          {/* Head */}
          <circle cx="70" cy="60" r="28" fill="#FFB35C" stroke="#6B3710" strokeWidth="3" />
          {/* Tabby stripes */}
          <path d="M64 34 L66 43 M70 33 L70 44 M76 34 L74 43" stroke="#D9741E" strokeWidth="3" strokeLinecap="round" />
          <polygon points="70,66 66,62 74,62" fill="#FF799E" />
          <path d="M63 70 Q70 75 77 70" stroke="#6B3710" strokeWidth="2.5" strokeLinecap="round" />
          <path d="M34 61 L47 63 M34 68 L47 67 M106 61 L93 63 M106 68 L93 67" stroke="#6B3710" strokeWidth="2.2" strokeLinecap="round" />
          <g className="pk-anim-blink">
            <circle cx="56" cy="56" r="4.3" fill="#2B1606" />
            <circle cx="54.6" cy="54.6" r="1.5" fill="#FFFFFF" />
            <circle cx="84" cy="56" r="4.3" fill="#2B1606" />
            <circle cx="82.6" cy="54.6" r="1.5" fill="#FFFFFF" />
          </g>
        </g>
      );

    case "bird":
      return (
        <g className="pk-anim-bird">
          <ellipse cx="68" cy="74" rx="28" ry="22" fill="#4DC3FF" stroke="#183B56" strokeWidth="3" />
          <ellipse cx="72" cy="82" rx="18" ry="12" fill="#E6F8FF" />
          <g className="pk-anim-wing">
            <path d="M48 72 C32 54, 58 44, 72 68 Z" fill="#209CEE" stroke="#183B56" strokeWidth="2.6" />
          </g>
          <polygon points="96,70 112,74 96,80" fill="#FFD83D" stroke="#8C5300" strokeWidth="2.4" strokeLinejoin="round" />
          <polygon points="40,74 22,64 26,82" fill="#209CEE" stroke="#183B56" strokeWidth="2.6" strokeLinejoin="round" />
          <circle cx="84" cy="67" r="4" fill="#183B56" />
          <circle cx="83" cy="65.8" r="1.4" fill="#FFFFFF" />
          <ellipse cx="79" cy="75" rx="4.5" ry="2.8" fill="#FF89B0" opacity="0.7" />
        </g>
      );

    case "bee":
      return (
        <g className="pk-anim-butterfly">
          <g className="pk-anim-wing">
            <ellipse cx="58" cy="48" rx="14" ry="20" transform="rotate(-20 58 48)" fill="#E3F8FF" stroke="#209CEE" strokeWidth="2.4" opacity="0.9" />
            <ellipse cx="80" cy="48" rx="14" ry="20" transform="rotate(20 80 48)" fill="#E3F8FF" stroke="#209CEE" strokeWidth="2.4" opacity="0.9" />
          </g>
          <ellipse cx="70" cy="76" rx="28" ry="21" fill="#FFD83D" stroke="#362204" strokeWidth="3" />
          <path d="M58 57 V95 M72 55 V97" stroke="#362204" strokeWidth="6.5" />
          <circle cx="87" cy="71" r="3.6" fill="#362204" />
          <path d="M84 80 Q89 84 93 79" stroke="#362204" strokeWidth="2.4" strokeLinecap="round" />
          <polygon points="42,76 32,76 42,72" fill="#362204" />
        </g>
      );

    case "butterfly":
      return (
        <g className="pk-anim-butterfly">
          <g className="pk-anim-wing">
            <ellipse cx="48" cy="56" rx="22" ry="18" transform="rotate(-20 48 56)" fill="#FF81B5" stroke="#6E2046" strokeWidth="2.6" />
            <circle cx="45" cy="54" r="6" fill="#FFD83D" />
            <ellipse cx="52" cy="84" rx="16" ry="13" transform="rotate(16 52 84)" fill="#B99AFF" stroke="#6E2046" strokeWidth="2.6" />
            <ellipse cx="92" cy="56" rx="22" ry="18" transform="rotate(20 92 56)" fill="#FF81B5" stroke="#6E2046" strokeWidth="2.6" />
            <circle cx="95" cy="54" r="6" fill="#FFD83D" />
            <ellipse cx="88" cy="84" rx="16" ry="13" transform="rotate(-16 88 84)" fill="#B99AFF" stroke="#6E2046" strokeWidth="2.6" />
          </g>
          <rect x="66" y="48" width="8" height="44" rx="4" fill="#5E3517" />
          <path d="M68 48 Q60 34 54 36 M72 48 Q80 34 86 36" stroke="#5E3517" strokeWidth="2.4" strokeLinecap="round" />
        </g>
      );
  }
}

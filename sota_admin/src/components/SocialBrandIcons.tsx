import React from "react";

export type SocialBrandPlatform =
  | "zalo_oa"
  | "zalo_personal"
  | "facebook_page"
  | "tiktok";

export function ZaloLogo({
  size = 40,
  badge,
}: {
  size?: number;
  badge?: "OA" | "QR";
}) {
  return (
    <div
      style={{ width: size, height: size }}
      className="relative shrink-0 inline-flex items-center justify-center rounded-xl bg-gradient-to-br from-[#0068FF] to-[#0095FF] shadow-sm select-none"
    >
      <svg
        viewBox="0 0 48 48"
        className="w-[78%] h-[78%]"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        {/* White speech bubble */}
        <path
          d="M24 7C13.5 7 5 14.16 5 23c0 4.92 2.64 9.32 6.8 12.25-.32 2.28-1.39 4.46-2.46 5.75-.3.36-.02.92.45.88 3.2-.27 6.36-1.45 8.53-2.66 1.82.51 3.76.78 5.68.78 10.5 0 19-7.16 19-16S34.5 7 24 7Z"
          fill="#FFFFFF"
        />
        {/* Crisp "Zalo" wordmark inside bubble */}
        <text
          x="24"
          y="26.5"
          textAnchor="middle"
          fill="#0068FF"
          fontFamily="system-ui, -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif"
          fontWeight="900"
          fontSize="12.5"
          letterSpacing="-0.4"
        >
          Zalo
        </text>
      </svg>

      {badge && size >= 32 && (
        <span
          className={`absolute -bottom-1 -right-1 rounded-md px-1 py-[1px] text-[9px] font-black leading-tight tracking-tight shadow-xs border border-white ${
            badge === "OA"
              ? "bg-amber-400 text-slate-950"
              : "bg-emerald-500 text-white"
          }`}
        >
          {badge}
        </span>
      )}
    </div>
  );
}

export function FacebookLogo({ size = 40 }: { size?: number }) {
  return (
    <div
      style={{ width: size, height: size }}
      className="relative shrink-0 inline-flex items-center justify-center rounded-xl bg-gradient-to-b from-[#1877F2] to-[#0D5BD9] shadow-sm select-none overflow-hidden"
    >
      <svg
        viewBox="0 0 36 36"
        className="w-[78%] h-[78%]"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <path
          d="M21.1 35V20.5h4.85l.73-5.65H21.1v-3.6c0-1.64.46-2.75 2.8-2.75h2.98V3.45A39.8 39.8 0 0 0 22.53 3c-4.3 0-7.25 2.63-7.25 7.46v4.39h-4.87v5.65h4.87V35h5.82Z"
          fill="#FFFFFF"
        />
      </svg>
    </div>
  );
}

export function TikTokLogo({ size = 40 }: { size?: number }) {
  return (
    <div
      style={{ width: size, height: size }}
      className="relative shrink-0 inline-flex items-center justify-center rounded-xl bg-[#0F0F13] shadow-sm ring-1 ring-slate-900/10 select-none"
    >
      <svg
        viewBox="0 0 48 48"
        className="w-[70%] h-[70%]"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        {/* Cyan offset layer */}
        <path
          d="M33.2 15.8a8.9 8.9 0 0 1-5.3-7.8h-5.3v21.3a4.6 4.6 0 1 1-3.2-4.4v-5.4a10 10 0 1 0 8.5 9.9V18.7a14.1 14.1 0 0 0 8.3 2.7v-5.2c-1 0-2-.15-3-.4Z"
          fill="#25F4EE"
          transform="translate(-1.4, -1.1)"
        />
        {/* Magenta/Red offset layer */}
        <path
          d="M33.2 15.8a8.9 8.9 0 0 1-5.3-7.8h-5.3v21.3a4.6 4.6 0 1 1-3.2-4.4v-5.4a10 10 0 1 0 8.5 9.9V18.7a14.1 14.1 0 0 0 8.3 2.7v-5.2c-1 0-2-.15-3-.4Z"
          fill="#FE2C55"
          transform="translate(1.4, 1.1)"
        />
        {/* Crisp white center glyph */}
        <path
          d="M33.2 15.8a8.9 8.9 0 0 1-5.3-7.8h-5.3v21.3a4.6 4.6 0 1 1-3.2-4.4v-5.4a10 10 0 1 0 8.5 9.9V18.7a14.1 14.1 0 0 0 8.3 2.7v-5.2c-1 0-2-.15-3-.4Z"
          fill="#FFFFFF"
        />
      </svg>
    </div>
  );
}

export function CloudflareLogo({
  size = 40,
  badge = "R2",
}: {
  size?: number;
  badge?: string | null;
}) {
  return (
    <div
      style={{ width: size, height: size }}
      className="relative shrink-0 inline-flex items-center justify-center rounded-xl bg-white shadow-sm ring-1 ring-orange-200 select-none"
    >
      <svg
        viewBox="0 0 64 40"
        className="w-[82%] h-[82%]"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        {/* Right golden-amber Cloudflare cloud */}
        <path
          d="M46.6 15.2c-.5 0-1 .04-1.5.12a.55.55 0 0 0-.44.38l-1.2 4.16c-.18.62-.11 1.19.2 1.62.29.4.78.64 1.37.67l4.66.28c.26.02.48.14.61.34.14.21.17.48.08.75-.16.48-.62.81-1.15.84l-4.85.28c-2.25.11-4.66 1.92-5.49 4.13l-.43 1.13a.38.38 0 0 0 .35.52h17.16c.35 0 .66-.23.77-.56A9.86 9.86 0 0 0 57.3 26c0-5.97-4.8-10.8-10.7-10.8Z"
          fill="#FAAE40"
        />
        {/* Left signature orange Cloudflare cloud */}
        <path
          d="M38.85 29.02c.2-.65.13-1.25-.2-1.7-.3-.41-.8-.66-1.42-.69l-20.38-.27a.61.61 0 0 1-.54-.33.68.68 0 0 1-.06-.61c.17-.49.64-.84 1.19-.87l20.57-.27c2.23-.11 4.65-1.91 5.49-4.12l1.29-3.39a.8.8 0 0 0 .04-.46C43.52 9.95 37.9 5.2 31.14 5.2c-6.18 0-11.41 3.99-13.27 9.54a6.45 6.45 0 0 0-4.53-1.26c-3.04.31-5.49 2.77-5.8 5.81a6.54 6.54 0 0 0 .17 2.28A8.6 8.6 0 0 0 1.5 29.8c0 .41.03.82.09 1.22.05.32.32.56.65.56h35.57c.38 0 .73-.25.85-.62l.19-.94Z"
          fill="#F38020"
        />
      </svg>

      {badge && size >= 32 && (
        <span className="absolute -bottom-1 -right-1 rounded-md bg-[#F38020] px-1 py-[1px] text-[9px] font-black leading-tight tracking-tight text-white shadow-xs border border-white">
          {badge}
        </span>
      )}
    </div>
  );
}

export function PlatformBrandLogo({
  platform,
  size = 40,
}: {
  platform: SocialBrandPlatform;
  size?: number;
}) {
  switch (platform) {
    case "zalo_oa":
      return <ZaloLogo size={size} badge="OA" />;
    case "zalo_personal":
      return <ZaloLogo size={size} badge="QR" />;
    case "facebook_page":
      return <FacebookLogo size={size} />;
    case "tiktok":
      return <TikTokLogo size={size} />;
  }
}

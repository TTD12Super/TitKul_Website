/**
 * Website identity. This site shares Sota with the main TITKUL website:
 * news and case studies are published here when "TITKUL Mầm non" is ticked in Sota.
 */
export type PublicSiteCode = "main" | "mamnon" | "phothong";

export const SITE_CODE: PublicSiteCode = (process.env.PUBLIC_SITE_CODE as PublicSiteCode | undefined) ?? "mamnon";
export const SITE_NAME = "TITKUL Mầm non";
export const SITE_TAGLINE = "Giải pháp chuyển đổi số và quản lý trường mầm non thông minh.";

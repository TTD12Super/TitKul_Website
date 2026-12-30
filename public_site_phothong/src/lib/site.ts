/**
 * Website identity. This site shares Sota with the main TITKUL website:
 * news and case studies are published here when "TITKUL Phổ thông" is ticked in Sota.
 */
export type PublicSiteCode = "main" | "mamnon" | "phothong";

export const SITE_CODE: PublicSiteCode = (process.env.PUBLIC_SITE_CODE as PublicSiteCode | undefined) ?? "phothong";
export const SITE_NAME = "TITKUL Phổ thông";
export const SITE_TAGLINE = "Giải pháp chuyển đổi số và quản lý trường học thông minh cấp Tiểu học, THCS, THPT.";

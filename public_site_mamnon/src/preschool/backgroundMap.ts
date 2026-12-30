/**
 * Central configuration for the 7 Storybook Background Illustrations
 * ("Hành trình khám phá thế giới tự nhiên: Bầu trời → Mặt đất → Lòng đất").
 *
 * To replace any background image later:
 * 1. Place the new WebP/PNG file in `public/assets/preschool/backgrounds/`
 * 2. Update `src` and (optionally) `desktopPos` / `tabletPos` / `mobilePos` below.
 */

export type NatureRealm = "sky" | "ground" | "underground";

export type PreschoolBgKey =
  | "bg01_sky_hero"
  | "bg02_sky_about"
  | "bg03_ground_products"
  | "bg04_ground_benefits"
  | "bg05_ground_stories"
  | "bg06_underground_discovery"
  | "bg07_underground_footer";

export interface PreschoolBackgroundConfig {
  key: PreschoolBgKey;
  realm: NatureRealm;
  realmLabelVi: string;
  title: string;
  src: string;
  width: number;
  height: number;
  eager?: boolean;
  sceneClass: string;
  veilClass: "pk-scene__veil--sky" | "pk-scene__veil--meadow" | "pk-scene__veil--underground";
  desktopPos: string;
  tabletPos: string;
  mobilePos: string;
}

export const PRESCHOOL_BACKGROUNDS: Record<PreschoolBgKey, PreschoolBackgroundConfig> = {
  bg01_sky_hero: {
    key: "bg01_sky_hero",
    realm: "sky",
    realmLabelVi: "Tầng 1 · Bầu trời rực rỡ",
    title: "Background 01 — Bầu trời cầu vồng & khinh khí cầu (Hero)",
    src: "/assets/preschool/backgrounds/bg-01-sky-hero.webp",
    width: 1344,
    height: 756,
    eager: true, // Only BG 01 is preloaded above the fold (Section 4.3 & 17)
    sceneClass: "pk-scene--sky",
    veilClass: "pk-scene__veil--sky",
    desktopPos: "center 38%",
    tabletPos: "center 35%",
    mobilePos: "62% 28%",
  },
  bg02_sky_about: {
    key: "bg02_sky_about",
    realm: "sky",
    realmLabelVi: "Tầng 1 · Tầng mây & mái trường",
    title: "Background 02 — Tầng mây hạ dần xuống ngôi trường mầm non (Giới thiệu TITKUL)",
    src: "/assets/preschool/backgrounds/bg-02-sky-about.webp",
    width: 1344,
    height: 756,
    sceneClass: "pk-scene--sky-lower",
    veilClass: "pk-scene__veil--sky",
    desktopPos: "center 52%",
    tabletPos: "center 55%",
    mobilePos: "center 60%",
  },
  bg03_ground_products: {
    key: "bg03_ground_products",
    realm: "ground",
    realmLabelVi: "Tầng 2 · Mặt đất & Khu vườn công nghệ",
    title: "Background 03 — Đồng cỏ xanh & ngôi nhà gỗ trường mầm non (Sản phẩm)",
    src: "/assets/preschool/backgrounds/bg-03-ground-products.webp",
    width: 1344,
    height: 756,
    sceneClass: "pk-scene--meadow",
    veilClass: "pk-scene__veil--meadow",
    desktopPos: "center 50%",
    tabletPos: "center 50%",
    mobilePos: "center 48%",
  },
  bg04_ground_benefits: {
    key: "bg04_ground_benefits",
    realm: "ground",
    realmLabelVi: "Tầng 2 · Sân chơi cùng nhau lớn khôn",
    title: "Background 04 — Sân chơi mầm non trên đồi cỏ (Lợi ích 3 nhóm đối tượng)",
    src: "/assets/preschool/backgrounds/bg-04-ground-benefits.webp",
    width: 1344,
    height: 756,
    sceneClass: "pk-scene--playground",
    veilClass: "pk-scene__veil--meadow",
    desktopPos: "center 50%",
    tabletPos: "center 52%",
    mobilePos: "center 46%",
  },
  bg05_ground_stories: {
    key: "bg05_ground_stories",
    realm: "ground",
    realmLabelVi: "Tầng 2 → 3 · Khu rừng cổ thụ & gốc cây",
    title: "Background 05 — Khu rừng kể chuyện & rễ cây dẫn xuống đất (Câu chuyện)",
    src: "/assets/preschool/backgrounds/bg-05-ground-stories.webp",
    width: 1344,
    height: 756,
    sceneClass: "pk-scene--forest",
    veilClass: "pk-scene__veil--meadow",
    desktopPos: "center 50%",
    tabletPos: "center 50%",
    mobilePos: "center 52%",
  },
  bg06_underground_discovery: {
    key: "bg06_underground_discovery",
    realm: "underground",
    realmLabelVi: "Tầng 3 · Lòng đất pha lê kỳ thú",
    title: "Background 06 — Thế giới lòng đất ấm áp, nấm phát sáng & khoáng thạch (Tin tức · Video · HDSD)",
    src: "/assets/preschool/backgrounds/bg-06-underground-discovery.webp",
    width: 1344,
    height: 756,
    sceneClass: "pk-scene--underground",
    veilClass: "pk-scene__veil--underground",
    desktopPos: "center 48%",
    tabletPos: "center 48%",
    mobilePos: "center 45%",
  },
  bg07_underground_footer: {
    key: "bg07_underground_footer",
    realm: "underground",
    realmLabelVi: "Tầng 3 · Ngôi làng hầm ấm áp",
    title: "Background 07 — Ngôi làng lòng đất & hòm thư khoáng thạch lấp lánh (Liên hệ & Footer)",
    src: "/assets/preschool/backgrounds/bg-07-underground-footer.webp",
    width: 1344,
    height: 756,
    sceneClass: "pk-scene--underground-deep",
    veilClass: "pk-scene__veil--underground",
    desktopPos: "center 55%",
    tabletPos: "center 55%",
    mobilePos: "center 50%",
  },
};

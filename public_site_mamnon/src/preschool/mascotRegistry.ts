/**
 * TITKUL Mầm non — Mascot Registry (Section 7 & Section 21)
 *
 * Every mascot renders a rich multi-layered hand-crafted SVG illustration by default.
 * To swap any mascot with an external transparent PNG/WebP later, set `customImageSrc`
 * on that mascot entry below (e.g. `"/assets/preschool/mascots/bear.webp"`).
 */

export type MascotId =
  | "bear"
  | "rabbit"
  | "giraffe"
  | "bird"
  | "bee"
  | "butterfly"
  | "squirrel"
  | "owl"
  | "mole"
  | "worm"
  | "ant"
  | "elephant"
  | "cat";

export interface MascotMeta {
  id: MascotId;
  nameVi: string;
  roleVi: string;
  realm: "sky" | "ground" | "underground";
  customImageSrc?: string;
}

export const MASCOT_REGISTRY: Record<MascotId, MascotMeta> = {
  bear: {
    id: "bear",
    nameVi: "Gấu Mật Ong",
    roleVi: "Chào đón & giới thiệu TITKUL",
    realm: "sky",
  },
  rabbit: {
    id: "rabbit",
    nameVi: "Thỏ Trắng Tinh Anh",
    roleVi: "Giới thiệu sản phẩm công nghệ mầm non",
    realm: "ground",
  },
  giraffe: {
    id: "giraffe",
    nameVi: "Hươu Cao Cổ Vui Vẻ",
    roleVi: "Giới thiệu lợi ích cho Nhà trường · Giáo viên · Phụ huynh",
    realm: "ground",
  },
  bird: {
    id: "bird",
    nameVi: "Chim Xanh Dẫn Đường",
    roleVi: "Dẫn hướng trên bầu trời & biển gỗ",
    realm: "sky",
  },
  bee: {
    id: "bee",
    nameVi: "Ong Vàng Chăm Chỉ",
    roleVi: "Hướng dẫn thao tác & CTA",
    realm: "ground",
  },
  butterfly: {
    id: "butterfly",
    nameVi: "Bướm Cầu Vồng",
    roleVi: "Trang trí thiên nhiên bầu trời & đồng cỏ",
    realm: "sky",
  },
  squirrel: {
    id: "squirrel",
    nameVi: "Sóc Nhỏ Mê Sách",
    roleVi: "Người kể chuyện tại Khu rừng cổ thụ",
    realm: "ground",
  },
  owl: {
    id: "owl",
    nameVi: "Cú Mèo Thông Thái",
    roleVi: "Quản thư Góc học tập & Hướng dẫn sử dụng",
    realm: "underground",
  },
  mole: {
    id: "mole",
    nameVi: "Chuột Chũi Đèn Lồng",
    roleVi: "Dẫn đường khám phá Bảng tin & Rạp chiếu phim lòng đất",
    realm: "underground",
  },
  worm: {
    id: "worm",
    nameVi: "Giun Đất Đội Lá",
    roleVi: "Bạn nhỏ vui nhộn dưới rễ cây cổ thụ",
    realm: "underground",
  },
  ant: {
    id: "ant",
    nameVi: "Kiến Nhỏ Kết Nối",
    roleVi: "Chăm chỉ chuyển tin dưới đường hầm pha lê",
    realm: "underground",
  },
  elephant: {
    id: "elephant",
    nameVi: "Voi Con Đưa Thư",
    roleVi: "Đón nhận lời nhắn tại Hòm thư TITKUL",
    realm: "underground",
  },
  cat: {
    id: "cat",
    nameVi: "Mèo Vàng Tạm Biệt",
    roleVi: "Vẫy tay chào tạm biệt ở cuối hành trình",
    realm: "underground",
  },
};

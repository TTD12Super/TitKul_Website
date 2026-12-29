import type { Metadata } from "next";
import { RebuildHomePage } from "@/components/RebuildHomePage";
import { getHome, getStaticPage } from "@/lib/publicApi";
import { getPublicLanguage } from "@/lib/language";

export const metadata: Metadata = {
  title: "TITKUL | Phần mềm ứng dụng AI & Quản lý trường học thông minh",
  description: "Công ty Cổ Phần Titkul được thành lập năm 2020, chuyên nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo và hệ thống quản lý trường học thông minh từ Mầm Non đến THPT kết nối CSDL dùng chung của Sở GD & ĐT Tp.HCM.",
  alternates: { canonical: "/trang-chu" },
};

export default async function CurrentHome() {
  const language = await getPublicLanguage();
  const [data, about] = await Promise.all([
    getHome("current", language).catch(() => null),
    getStaticPage("gioi-thieu", language).then((response) => response.item).catch(() => null),
  ]);
  return <RebuildHomePage data={data} about={about} />;
}

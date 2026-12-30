import type { Metadata } from "next";
import { LandingPage } from "@/components/LandingPage";
import { getPublicSiteConfig } from "@/lib/publicApi";

export const metadata: Metadata = {
  title: "Giải pháp chuyển đổi số giáo dục & Trường học thông minh",
  description:
    "Công ty Cổ Phần Titkul được thành lập năm 2020, chuyên về nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo phục vụ chuyển đổi số cho cơ quan, ban ngành và hệ thống quản lý trường học thông minh kết nối CSDL dùng chung của Sở GD & ĐT Tp.HCM.",
  alternates: { canonical: "/" },
};

export default async function Home() {
  let contact = null;
  try {
    contact = await getPublicSiteConfig();
  } catch {
    contact = null;
  }
  const rawPreschoolUrl = process.env.TITKUL_PRESCHOOL_URL;
  const preschoolUrl =
    rawPreschoolUrl !== undefined
      ? rawPreschoolUrl.trim()
      : process.env.NODE_ENV === "production"
        ? ""
        : "http://127.0.0.1:3002/";
  return <LandingPage contact={contact} preschoolUrl={preschoolUrl} />;
}

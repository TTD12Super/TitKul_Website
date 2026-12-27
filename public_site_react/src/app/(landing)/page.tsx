import type { Metadata } from "next";
import { LandingPage } from "@/components/LandingPage";
import { getPublicSiteConfig } from "@/lib/publicApi";

export const metadata: Metadata = {
  title: "Giải pháp chuyển đổi số giáo dục",
  description: "Công ty Cổ phần TITKUL phát triển phần mềm, AI và AIoT hỗ trợ quản lý giáo dục, kết nối gia đình với nhà trường.",
  alternates: { canonical: "/" },
};

export default async function Home() {
  let contact = null;
  try {
    contact = await getPublicSiteConfig();
  } catch {
    contact = null;
  }
  return <LandingPage contact={contact} />;
}

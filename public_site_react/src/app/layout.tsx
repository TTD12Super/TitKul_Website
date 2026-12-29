import type { Metadata } from "next";
import { PublicVisitTracker } from "@/components/PublicVisitTracker";
import { getPublicLanguage } from "@/lib/language";
import "./globals.css";
import "@/styles/public-forms.css";

export const metadata: Metadata = {
  metadataBase: new URL(process.env.PUBLIC_SITE_URL ?? "http://127.0.0.1:3001"),
  title: {
    default: "TITKUL | Giải pháp chuyển đổi số giáo dục",
    template: "%s | TITKUL",
  },
  description: "Công ty Cổ Phần Titkul chuyên nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo, chuyển đổi số cho cơ quan, ban ngành, doanh nghiệp và hệ thống quản lý trường học thông minh kết nối CSDL dùng chung của Sở GD & ĐT Tp.HCM.",
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const language = await getPublicLanguage();
  return (
    <html lang={language}>
      <head>
      <link rel="stylesheet" href="/deliverables/titkul-ui-redesign/tailwind.css" />
        <link rel="stylesheet" href="/assets/css/titkul-tailwind.css" />
        <link rel="stylesheet" href="/assets/css/titkul-landing-intro.css" />
        <link rel="stylesheet" href="/css/react-utilities.css" />
        <link rel="stylesheet" href="/assets/css/titkul-live.css" />
        <link rel="stylesheet" href="/assets/css/font-awesome.css" />
        <link rel="stylesheet" href="/css/public-mobile.css" />
        <link rel="stylesheet" href="/css/public-contact.css" />
      </head>
      <body>
        <PublicVisitTracker />
        {children}
      </body>
    </html>
  );
}

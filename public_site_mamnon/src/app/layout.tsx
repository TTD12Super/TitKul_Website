import type { Metadata } from "next";
import { Baloo_2, Nunito } from "next/font/google";
import { PublicVisitTracker } from "@/components/PublicVisitTracker";
import { getPublicLanguage } from "@/lib/language";
import "./globals.css";
import "@/styles/public-forms.css";
import "@/styles/preschool/tokens.css";
import "@/styles/preschool/animations.css";
import "@/styles/preschool/theme.css";

const balooDisplay = Baloo_2({
  subsets: ["latin", "vietnamese"],
  weight: ["600", "700", "800"],
  variable: "--font-preschool-display",
  display: "swap",
});

const nunitoBody = Nunito({
  subsets: ["latin", "vietnamese"],
  weight: ["500", "600", "700", "800"],
  variable: "--font-preschool-body",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL(process.env.PUBLIC_SITE_URL ?? "http://127.0.0.1:3002"),
  title: {
    default: "TITKUL Mầm non — Công nghệ đồng hành cùng trường mầm non",
    template: "%s | TITKUL Mầm non",
  },
  description:
    "Thế giới công nghệ thân thiện dành riêng cho trường mầm non từ Công ty Cổ Phần TITKUL: Website Quản Lý Trường Mầm Non, Sổ bé ngoan điện tử, Thực đơn dinh dưỡng BMI và Zalo MiniApp kết nối phụ huynh.",
};

export default async function RootLayout({ children }: Readonly<{ children: React.ReactNode }>) {
  const language = await getPublicLanguage();
  return (
    <html lang={language} className={`${balooDisplay.variable} ${nunitoBody.variable}`}>
      <head>
        <link rel="stylesheet" href="/css/react-utilities.css" />
        <link rel="stylesheet" href="/assets/css/titkul-live.css" />
        <link rel="stylesheet" href="/assets/css/font-awesome.css" />
      </head>
      <body className="pk-world">
        <PublicVisitTracker />
        {children}
      </body>
    </html>
  );
}

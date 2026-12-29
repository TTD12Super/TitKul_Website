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
  description: "Công ty Cổ phần TITKUL phát triển phần mềm, AI và AIoT phục vụ chuyển đổi số giáo dục.",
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

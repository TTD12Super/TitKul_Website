import type { Metadata } from "next";
import { ContactPage } from "@/components/ContactPage";

export const metadata: Metadata = {
  title: "Liên hệ TITKUL",
  description: "Liên hệ đội ngũ TITKUL để trao đổi nhu cầu, sắp xếp demo và tư vấn lộ trình triển khai.",
  alternates: { canonical: "/lien-he" },
};

export default function ContactRoute() {
  return <ContactPage />;
}

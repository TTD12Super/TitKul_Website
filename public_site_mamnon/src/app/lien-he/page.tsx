import type { Metadata } from "next";
import { ContactPage } from "@/components/ContactPage";

export const metadata: Metadata = {
  title: "Liên hệ tư vấn",
  description: "Kết nối cùng đội ngũ TITKUL Mầm non để đăng ký trải nghiệm demo, khảo sát thực tế và tập huấn tại trường.",
  alternates: { canonical: "/lien-he" },
};

export default function ContactRoute() {
  return <ContactPage />;
}

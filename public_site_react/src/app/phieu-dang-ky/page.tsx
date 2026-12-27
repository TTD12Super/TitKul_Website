import type { Metadata } from "next";
import { RegistrationFormPage } from "@/components/RegistrationFormPage";

export const metadata: Metadata = {
  title: "Phiếu đăng ký sử dụng dịch vụ phần mềm TITKUL",
  description: "Phiếu đăng ký tư vấn và trải nghiệm dịch vụ phần mềm TITKUL.",
  robots: { index: false, follow: true },
};

export default function RegistrationRoute() {
  return <RegistrationFormPage kind="consultation" />;
}

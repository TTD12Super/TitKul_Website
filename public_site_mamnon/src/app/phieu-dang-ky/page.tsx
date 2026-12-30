import type { Metadata } from "next";
import { RegistrationFormPage } from "@/components/RegistrationFormPage";

export const metadata: Metadata = {
  title: "Phiếu đăng ký dịch vụ mầm non",
  description: "Đăng ký trải nghiệm dịch vụ phần mềm quản lý trường mầm non thông minh TITKUL.",
  alternates: { canonical: "/phieu-dang-ky" },
};

export default function RegistrationRoute() {
  return <RegistrationFormPage kind="consultation" />;
}

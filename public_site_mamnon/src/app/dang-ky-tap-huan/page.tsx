import type { Metadata } from "next";
import { RegistrationFormPage } from "@/components/RegistrationFormPage";

export const metadata: Metadata = {
  title: "Đăng ký tập huấn giáo viên",
  description: "Đăng ký lịch tập huấn trực tiếp tại nhà trường cùng đội ngũ kỹ thuật TITKUL.",
  alternates: { canonical: "/dang-ky-tap-huan" },
};

export default function TrainingRegistrationRoute() {
  return <RegistrationFormPage kind="training" />;
}

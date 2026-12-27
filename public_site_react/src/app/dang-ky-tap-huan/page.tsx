import type { Metadata } from "next";
import { RegistrationFormPage } from "@/components/RegistrationFormPage";

export const metadata: Metadata = {
  title: "Phiếu đăng ký tập huấn TITKUL",
  description: "Đăng ký tập huấn, hướng dẫn sử dụng và cập nhật tính năng mới của TITKUL.",
  robots: { index: false, follow: true },
};

export default function TrainingRegistrationRoute() {
  return <RegistrationFormPage kind="training" />;
}

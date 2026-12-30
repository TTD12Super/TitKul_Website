import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Phiếu đăng ký", alternates: { canonical: "/phieu-dang-ky" } };
export default function Route() { return <SitePlaceholderPage title="Phiếu đăng ký" />; }

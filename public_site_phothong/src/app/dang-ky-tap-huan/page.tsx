import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Đăng ký tập huấn", alternates: { canonical: "/dang-ky-tap-huan" } };
export default function Route() { return <SitePlaceholderPage title="Đăng ký tập huấn" />; }

import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Tính năng nổi bật", alternates: { canonical: "/tinh-nang-noi-bat" } };
export default function Route() { return <SitePlaceholderPage title="Tính năng nổi bật" />; }

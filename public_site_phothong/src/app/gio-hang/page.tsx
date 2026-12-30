import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Giỏ hàng", alternates: { canonical: "/gio-hang" } };
export default function Route() { return <SitePlaceholderPage title="Giỏ hàng" />; }

import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Tìm kiếm", alternates: { canonical: "/tim-kiem" } };
export default function Route() { return <SitePlaceholderPage title="Tìm kiếm" />; }

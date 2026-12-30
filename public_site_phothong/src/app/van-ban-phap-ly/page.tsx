import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Văn bản pháp lý", alternates: { canonical: "/van-ban-phap-ly" } };
export default function Route() { return <SitePlaceholderPage title="Văn bản pháp lý" />; }

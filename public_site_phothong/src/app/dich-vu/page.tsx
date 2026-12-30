import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Dịch vụ", alternates: { canonical: "/dich-vu" } };
export default function Route() { return <SitePlaceholderPage title="Dịch vụ" />; }

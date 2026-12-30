import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Liên hệ", alternates: { canonical: "/lien-he" } };
export default function Route() { return <SitePlaceholderPage title="Liên hệ" />; }

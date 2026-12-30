import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Dự án", alternates: { canonical: "/du-an" } };
export default function Route() { return <SitePlaceholderPage title="Dự án" />; }

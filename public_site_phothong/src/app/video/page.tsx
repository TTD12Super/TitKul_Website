import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Video", alternates: { canonical: "/video" } };
export default function Route() { return <SitePlaceholderPage title="Video" />; }

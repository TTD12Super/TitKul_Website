import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Giới thiệu", alternates: { canonical: "/gioi-thieu" } };
export default function Route() { return <SitePlaceholderPage title="Giới thiệu" />; }

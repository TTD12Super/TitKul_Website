import type { Metadata } from "next";
import { SitePlaceholderPage } from "@/components/SitePlaceholderPage";

export const metadata: Metadata = { title: "Sản phẩm", alternates: { canonical: "/san-pham" } };
export default function Route() { return <SitePlaceholderPage title="Sản phẩm" />; }

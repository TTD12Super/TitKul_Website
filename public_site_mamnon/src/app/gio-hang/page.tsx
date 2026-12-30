import type { Metadata } from "next";
import { PublicCartPage } from "@/components/PublicCartPage";

export const metadata: Metadata = {
  title: "Giỏ giải pháp",
  alternates: { canonical: "/gio-hang" },
};

export default function CartRoute() {
  return <PublicCartPage />;
}

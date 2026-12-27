import type { Metadata } from "next";
import { PublicCartPage } from "@/components/PublicCartPage";

export const metadata: Metadata = {
  title: "Giỏ hàng",
  robots: { index: false, follow: true },
};

export default function CartRoute() {
  return <PublicCartPage />;
}

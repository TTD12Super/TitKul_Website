import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ProductDetailPage } from "@/components/ProductDetailPage";
import { ProductsListPage } from "@/components/ProductsListPage";
import { getProductDetail, getProducts, type PublicProduct } from "@/lib/publicApi";
import { cleanProductText, productKeyFor, productPresets, websiteProductCopy } from "@/lib/productCatalog";
import { getPublicLanguage } from "@/lib/language";

type ProductSearchParams = Promise<{ detail?: string | string[] }>;

export async function generateMetadata({ searchParams }: { searchParams: ProductSearchParams }): Promise<Metadata> {
  const language = await getPublicLanguage();
  const params = await searchParams;
  const selectedDetail = Array.isArray(params.detail) ? params.detail[0] : params.detail;
  const keyName = selectedDetail ? detailKey(selectedDetail) : null;
  if (!keyName) {
    return {
      title: "Sản phẩm và giải pháp",
      description: "Khám phá hệ sinh thái Website Quản Lý Trường Học, HDSchool, H2School và TITKUL Zalo MiniApp.",
      alternates: { canonical: "/san-pham" },
    };
  }

  const preset = productPresets.find((item) => item.key === keyName);
  if (keyName === "website") {
    return { title: preset?.detailTitle ?? "Website Quản Lý Trường Học", description: cleanProductText(websiteProductCopy.description), alternates: { canonical: "/san-pham" } };
  }

  try {
    const { items } = await getProducts(1, 60, language);
    const product = items.find((item) => productKeyFor(`${item.title} ${item.slug_vi}`) === keyName);
    return {
      title: preset?.detailTitle ?? product?.title ?? "Sản phẩm TITKUL",
      description: cleanProductText(product?.summary ?? preset?.description) || undefined,
      alternates: { canonical: "/san-pham" },
    };
  } catch {
    return { title: preset?.detailTitle ?? "Sản phẩm TITKUL", description: cleanProductText(preset?.description) || undefined, alternates: { canonical: "/san-pham" } };
  }
}

function detailKey(value: string): string | null {
  const key = value.toLowerCase();
  return productPresets.find((preset) => preset.key === key)?.key ?? productKeyFor(key);
}

function staticWebsiteProduct(): PublicProduct {
  return {
    id: 0,
    title: "Website Quản Lý Trường Học",
    slug_vi: "website",
    summary: websiteProductCopy.description,
    body: websiteProductCopy.body.map((paragraph) => `<p>${paragraph}</p>`).join(""),
  };
}

export default async function ProductsRoute({ searchParams }: { searchParams: ProductSearchParams }) {
  const language = await getPublicLanguage();
  const params = await searchParams;
  const selectedDetail = Array.isArray(params.detail) ? params.detail[0] : params.detail;

  if (!selectedDetail) {
    let items: PublicProduct[] = [];
    try {
      items = (await getProducts(1, 60, language)).items;
    } catch {
      items = [];
    }
    return <ProductsListPage products={items} />;
  }

  const keyName = detailKey(selectedDetail);
  if (!keyName) notFound();

  if (keyName === "website") {
    return <ProductDetailPage product={staticWebsiteProduct()} keyName="website" staticSpec />;
  }

  let items: PublicProduct[] = [];
  try {
    items = (await getProducts(1, 60, language)).items;
  } catch {
    items = [];
  }
  const product = items.find((item) => productKeyFor(`${item.title} ${item.slug_vi}`) === keyName);
  if (!product) notFound();
  let detail;
  try {
    detail = await getProductDetail(product.slug_vi, language);
  } catch {
    detail = undefined;
  }
  return <ProductDetailPage product={product} keyName={keyName} detail={detail} staticSpec={keyName === "miniapp"} />;
}

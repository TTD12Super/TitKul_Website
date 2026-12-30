import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ProductDetailPage } from "@/components/ProductDetailPage";
import { ProductsListPage } from "@/components/ProductsListPage";
import { getProductDetail, getProducts, type PublicProduct } from "@/lib/publicApi";
import { cleanProductText, productKeyFor, productPresets, websiteProductCopy, type ProductPreset } from "@/lib/productCatalog";
import { getPublicLanguage } from "@/lib/language";

type ProductSearchParams = Promise<{ detail?: string | string[] }>;

function detailKey(value: string): ProductPreset["key"] | null {
  const key = value.toLowerCase();
  return productPresets.find((preset) => preset.key === key)?.key ?? productKeyFor(key);
}

function staticPresetProduct(presetKey: ProductPreset["key"]): PublicProduct {
  const preset = productPresets.find((p) => p.key === presetKey) ?? productPresets[0];
  if (presetKey === "website") {
    return {
      id: 0,
      title: "Website Quản Lý Trường Học",
      slug_vi: "website",
      summary: websiteProductCopy.description,
      body: websiteProductCopy.body.map((p) => `<p>${p}</p>`).join(""),
    };
  }
  return {
    id: 0,
    title: preset.detailTitle,
    slug_vi: preset.key,
    summary: preset.description,
    body: `<p>${preset.description}</p>`,
    photo: preset.images[0],
  };
}

export async function generateMetadata({ searchParams }: { searchParams: ProductSearchParams }): Promise<Metadata> {
  const language = await getPublicLanguage();
  const params = await searchParams;
  const selectedDetail = Array.isArray(params.detail) ? params.detail[0] : params.detail;
  const keyName = selectedDetail ? detailKey(selectedDetail) : null;
  if (!keyName) {
    return {
      title: "Sản phẩm & Giải pháp Trường Mầm non",
      description:
        "Khám phá Website Quản Lý Trường Mầm Non, TITKUL Zalo MiniApp, H2School và hệ sinh thái công nghệ giáo dục TITKUL.",
      alternates: { canonical: "/san-pham" },
    };
  }

  const preset = productPresets.find((item) => item.key === keyName);
  try {
    const { items } = await getProducts(1, 60, language);
    const product = items.find((item) => productKeyFor(`${item.title} ${item.slug_vi}`) === keyName);
    return {
      title: preset?.detailTitle ?? product?.title ?? "Sản phẩm TITKUL Mầm non",
      description: cleanProductText(product?.summary ?? preset?.description) || undefined,
      alternates: { canonical: `/san-pham?detail=${keyName}` },
    };
  } catch {
    return {
      title: preset?.detailTitle ?? "Sản phẩm TITKUL Mầm non",
      description: cleanProductText(preset?.description) || undefined,
      alternates: { canonical: `/san-pham?detail=${keyName}` },
    };
  }
}

export default async function ProductsRoute({ searchParams }: { searchParams: ProductSearchParams }) {
  const language = await getPublicLanguage();
  const params = await searchParams;
  const selectedDetail = Array.isArray(params.detail) ? params.detail[0] : params.detail;

  let items: PublicProduct[] = [];
  try {
    items = (await getProducts(1, 60, language)).items;
  } catch {
    items = [];
  }

  if (!selectedDetail) {
    return <ProductsListPage products={items} />;
  }

  const keyName = detailKey(selectedDetail);
  if (!keyName) notFound();

  if (keyName === "website") {
    return <ProductDetailPage product={staticPresetProduct("website")} keyName="website" staticSpec />;
  }

  const matched = items.find((item) => productKeyFor(`${item.title} ${item.slug_vi}`) === keyName);
  if (!matched) {
    return <ProductDetailPage product={staticPresetProduct(keyName)} keyName={keyName} staticSpec />;
  }

  let detail;
  try {
    detail = await getProductDetail(matched.slug_vi, language);
  } catch {
    detail = undefined;
  }
  return (
    <ProductDetailPage
      product={matched}
      keyName={keyName}
      detail={detail}
      staticSpec={keyName === "miniapp"}
    />
  );
}

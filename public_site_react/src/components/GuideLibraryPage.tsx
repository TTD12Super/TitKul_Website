import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { SafeImage } from "./SafeImage";
import { getArticle, getArticles, getProductDetail, getProducts } from "@/lib/publicApi";
import type { PublicArticle, PublicArticleDetail } from "@/lib/publicApi";
import type { PublicLanguage } from "@/lib/language";
import { cleanProductText, productDetailCopy, productKeyFor, productPresets } from "@/lib/productCatalog";
import { classifyGuideAudience, classifyGuideProduct, shouldDisplayGuideResource, type GuideProductKey } from "@/lib/guideClassification";

export type GuideResource = {
  product: GuideProductKey;
  audience: string;
  title: string;
  href: string;
  format: string;
  available?: boolean;
};

const productOrder: GuideProductKey[] = ["website", "miniapp"];

const productNames: Record<GuideProductKey, string> = {
  website: "Website Quản Lý Trường Học",
  hdschool: "HDSchool",
  h2school: "H2School",
  miniapp: "Zalo MiniApp",
};

export type { GuideProductKey } from "@/lib/guideClassification";

function normalized(value: string): string {
  return value.toLocaleLowerCase("vi-VN").normalize("NFD").replace(/[\u0300-\u036f]/g, "").replace(/đ/g, "d");
}

function publicGuideFileUrl(slug: string, value: string): string {
  const filename = value.replace(/\\/g, "/").split("/").pop() ?? value;
  return `/public-media/guides/${encodeURIComponent(slug)}/${encodeURIComponent(filename)}`;
}

function fileFormat(value: string, video: boolean): string {
  if (video) return "Video";
  const extension = value.split("?")[0].split(".").pop()?.toLocaleLowerCase("en-US");
  if (extension === "pdf") return "PDF";
  if (extension === "doc" || extension === "docx") return "Word";
  return "Tài liệu";
}

function articleResources(article: PublicArticle, detail: PublicArticleDetail): GuideResource[] {
  const resources: GuideResource[] = [];
  for (const attachment of detail.gallery ?? []) {
    const title = cleanProductText(attachment.title) || "Tài liệu hướng dẫn";
    const file = attachment.taptin?.trim() ?? "";
    const video = attachment.link_video?.trim() ?? "";
    if (!file && !video) continue;

    const product = classifyGuideProduct(`${title} ${file}`) ?? classifyGuideProduct(`${article.title} ${article.slug_vi ?? ""}`);
    if (!product) continue;
    resources.push({
      product,
      audience: classifyGuideAudience(`${article.title} ${article.slug_vi ?? ""} ${title} ${file}`),
      title,
      href: video || publicGuideFileUrl(article.slug_vi ?? "", file),
      format: fileFormat(file || video, Boolean(video)),
      available: video ? true : attachment.file_available ?? true,
    });
  }
  return resources;
}

export async function apiGuideResources(language: PublicLanguage): Promise<GuideResource[]> {
  let list: Awaited<ReturnType<typeof getArticles>>;
  try {
    list = await getArticles("huong-dan", 1, 60, language);
  } catch {
    return [];
  }

  const details = await Promise.all(list.items.map(async (article) => {
    if (!article.slug_vi) return null;
    try {
      return { article, detail: await getArticle(article.slug_vi, "huong-dan", language) };
    } catch {
      return null;
    }
  }));
  const articleItems = details.flatMap((entry) => entry ? articleResources(entry.article, entry.detail) : []);
  const productItems = await productVideoResources(language);
  return [...articleItems, ...productItems];
}

async function productVideoResources(language: PublicLanguage): Promise<GuideResource[]> {
  let products: Awaited<ReturnType<typeof getProducts>>;
  try {
    products = await getProducts(1, 60, language);
  } catch {
    return [];
  }

  const details = await Promise.all(products.items.map(async (product) => {
    const productKey = productKeyFor(`${product.title} ${product.slug_vi}`);
    if (!productKey || !product.slug_vi) return null;
    try {
      return { productKey, detail: await getProductDetail(product.slug_vi, language) };
    } catch {
      return null;
    }
  }));

  return details.flatMap((entry) => {
    if (!entry) return [];
    return entry.detail.videos.flatMap((video) => {
      const title = cleanProductText(video.title);
      const normalizedTitle = normalized(title);
      const href = video.link_video?.trim() ?? "";
      if (!href || (!normalizedTitle.includes("hdsd") && !normalizedTitle.includes("huong dan"))) return [];
      return [{
        product: entry.productKey as GuideProductKey,
        audience: classifyGuideAudience(title),
        title: title || "Video hướng dẫn sử dụng",
        href,
        format: "Video",
      }];
    });
  });
}

function catalogResources(): GuideResource[] {
  const resources: GuideResource[] = [];
  for (const product of productOrder) {
    const entries = productDetailCopy[product]?.resources ?? [];
    for (const resource of entries) {
      resources.push({
        product,
        audience: classifyGuideAudience(`${resource.typeLabel} ${resource.title}`),
        title: resource.title,
        href: resource.url,
        format: resource.kind === "video" ? "Video" : resource.kind === "word" ? "Word" : "PDF",
      });
    }
  }
  return resources;
}

function allGuideResources(apiResources: GuideResource[]): GuideResource[] {
  const resources = [...apiResources, ...catalogResources()].filter(shouldDisplayGuideResource);
  const unique = new Map<string, GuideResource>();
  for (const resource of resources) {
    const key = `${resource.product}|${resource.audience}|${resource.href}`;
    if (!unique.has(key)) unique.set(key, resource);
  }
  return [...unique.values()];
}

function productImage(product: GuideProductKey): string {
  return productPresets.find((item) => item.key === product)?.images[0] ?? "/assets/images/titkul/practical/school-solution-demo.png";
}

function ResourceCard({ resource }: { resource: GuideResource }) {
  const content = <>
    <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl text-[10px] font-extrabold uppercase tracking-wide ${resource.available === false ? "bg-slate-100 text-slate-500" : "bg-tk-blue-soft text-tk-blue"}`}>{resource.format}</span>
    <span className="min-w-0 flex-1">
      <strong className={`block text-sm leading-snug ${resource.available === false ? "text-slate-600" : "text-tk-navy group-hover:text-tk-blue"}`}>{resource.title}</strong>
      <small className="mt-1 block text-[11px] text-tk-muted">{resource.audience}</small>
      {resource.available === false && <small className="mt-1 block text-[11px] font-semibold text-tk-red">Tệp chưa có trên máy chủ hiện tại</small>}
    </span>
    <span className={`shrink-0 text-lg font-bold ${resource.available === false ? "text-slate-400" : "text-tk-blue"}`} aria-hidden="true">{resource.available === false ? "—" : "↗"}</span>
  </>;

  if (resource.available === false) {
    return <div aria-disabled="true" className="group flex min-w-0 items-center gap-4 rounded-2xl border border-dashed border-tk-line bg-slate-50 p-4">{content}</div>;
  }
  return <a href={resource.href} target="_blank" rel="noreferrer" className="group flex min-w-0 items-center gap-4 rounded-2xl border border-tk-line bg-white p-4 transition hover:border-tk-blue/50 hover:shadow-md">{content}</a>;
}

export function GuideLibraryPage({ apiResources }: { apiResources: GuideResource[] }) {
  const resources = allGuideResources(apiResources);
  const groups = productOrder.map((product) => ({
    product,
    resources: resources.filter((resource) => resource.product === product),
  })).filter((group) => group.resources.length > 0);

  return <>
    <RebuildHeader />
    <main data-view="guide-library" className="overflow-x-clip bg-white">
      <section className="relative overflow-hidden border-b border-tk-line bg-white py-16 lg:py-20 tk-dot-light">
        <div className="absolute -right-20 -top-20 h-72 w-72 rounded-full border border-dashed border-tk-blue/20 tk-spin-slow" aria-hidden="true" />
        <div className="relative z-10 mx-auto max-w-7xl px-6 text-center">
          <span className="inline-flex items-center gap-2 rounded-full bg-tk-blue-soft px-3.5 py-1 text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue"><span className="h-1.5 w-1.5 rounded-full bg-tk-red" />Thư viện HDSD TITKUL</span>
          <h1 className="tk-hero-title mt-4 text-4xl font-extrabold tracking-tight text-tk-navy sm:text-5xl">Hướng dẫn sử dụng</h1>
          <p className="mx-auto mt-4 max-w-2xl text-sm leading-relaxed text-tk-muted sm:text-base">Chọn sản phẩm và tìm tài liệu phù hợp với Ban Giám Hiệu, giáo viên, phụ huynh, học sinh hoặc cấp học.</p>
          {groups.length > 0 && <nav aria-label="Chọn sản phẩm" className="mt-7 flex flex-wrap justify-center gap-2">
            {groups.map(({ product }) => <a key={product} href={`#guide-${product}`} className="rounded-full border border-tk-line bg-white px-4 py-2 text-xs font-bold text-tk-navy transition hover:border-tk-blue hover:text-tk-blue">{productNames[product]}</a>)}
          </nav>}
        </div>
      </section>

      <div className="mx-auto max-w-7xl space-y-14 px-6 py-14 sm:py-16">
        {groups.map(({ product, resources: productResources }, index) => {
          const audiences = [...new Set(productResources.map((resource) => resource.audience))];
          return <section key={product} id={`guide-${product}`} className="scroll-mt-28">
            <header className="grid gap-5 rounded-3xl border border-tk-line bg-tk-mist p-5 sm:grid-cols-[150px_1fr] sm:items-center sm:p-7">
              <div className="flex h-28 items-center justify-center overflow-hidden rounded-2xl border border-tk-line bg-white p-2 sm:h-32">
                <SafeImage src={productImage(product)} alt={productNames[product]} className="h-full w-full rounded-xl object-contain" loading="lazy" />
              </div>
              <div>
                <p className="text-[10px] font-bold uppercase tracking-[0.18em] text-tk-blue">Sản phẩm {String(index + 1).padStart(2, "0")}</p>
                <h2 className="mt-1 text-2xl font-extrabold text-tk-navy sm:text-3xl">{productNames[product]}</h2>
                <p className="mt-2 text-sm text-tk-muted">Tài liệu được sắp xếp theo nhóm người sử dụng và nội dung hiện có.</p>
              </div>
            </header>
            <div className="mt-6 grid gap-7 lg:grid-cols-2">
              {audiences.map((audience) => <section key={audience} aria-labelledby={`${product}-${audience.replace(/\W+/g, "-")}`}>
                <h3 id={`${product}-${audience.replace(/\W+/g, "-")}`} className="mb-3 flex items-center gap-2 text-base font-extrabold text-tk-navy"><span className="h-2 w-2 rounded-full bg-tk-red" />{audience}</h3>
                <div className="space-y-3">{productResources.filter((resource) => resource.audience === audience).map((resource) => <ResourceCard key={`${resource.href}-${resource.title}`} resource={resource} />)}</div>
              </section>)}
            </div>
          </section>;
        })}
      </div>
      <section className="border-y border-tk-line bg-tk-mist py-14">
        <div className="mx-auto flex max-w-7xl flex-col items-start justify-between gap-5 px-6 sm:flex-row sm:items-center">
          <div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Cần hỗ trợ thêm?</p><h2 className="mt-1 text-xl font-extrabold text-tk-navy sm:text-2xl">TITKUL sẵn sàng hướng dẫn theo quy trình của đơn vị</h2></div>
          <a href="/lien-he" className="rounded-full bg-tk-blue px-6 py-3 text-sm font-bold text-white transition hover:bg-tk-blue-dark">Liên hệ TITKUL ↗</a>
        </div>
      </section>
    </main>
    <SiteFooter />
  </>;
}


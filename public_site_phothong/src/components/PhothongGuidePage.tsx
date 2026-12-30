import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { SafeImage } from "./SafeImage";
import type { SiteGuide } from "@/lib/publicApi";
import { SITE_NAME } from "@/lib/site";

const PRODUCT_ORDER: SiteGuide["product"][] = ["website", "miniapp", "hdschool", "h2school"];
const PRODUCT_NAMES: Record<SiteGuide["product"], string> = {
  website: "Website Quản Lý Trường Học",
  miniapp: "TITKUL Zalo MiniApp",
  hdschool: "Ứng dụng HDSchool",
  h2school: "Ứng dụng H2School",
};

/**
 * HDSD block for the Phổ thông website. Content comes only from Sota's
 * "HDSD Phổ thông" collection (`guide-phothong`), never from the other sites.
 */
export function PhothongGuidePage({ guides }: { guides: SiteGuide[] }) {
  const groups = PRODUCT_ORDER.map((product) => ({
    product,
    items: guides.filter((guide) => guide.product === product),
  })).filter((group) => group.items.length > 0);

  return <>
    <RebuildHeader />
    <main data-view="guide-library" className="bg-white overflow-x-clip">
      <section className="relative overflow-hidden border-b border-tk-line bg-white py-16 lg:py-20 tk-dot-light">
        <div className="relative z-10 mx-auto max-w-7xl px-6 text-center space-y-4">
          <span className="inline-flex items-center gap-2 rounded-full bg-tk-blue-soft px-3.5 py-1 text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">
            <span className="h-1.5 w-1.5 rounded-full bg-tk-red" />{SITE_NAME}
          </span>
          <h1 className="tk-hero-title text-4xl font-extrabold tracking-tight text-tk-navy sm:text-5xl">Hướng dẫn sử dụng</h1>
          <p className="mx-auto max-w-2xl text-sm leading-relaxed text-tk-muted sm:text-base">
            Tài liệu và video hướng dẫn dành cho Ban Giám Hiệu, giáo viên, phụ huynh và học sinh các cấp Tiểu học – THCS – THPT.
          </p>
          {groups.length > 1 && <nav aria-label="Chọn sản phẩm" className="flex flex-wrap justify-center gap-2 pt-2">
            {groups.map(({ product }) => <a key={product} href={`#guide-${product}`} className="rounded-full border border-tk-line bg-white px-4 py-2 text-xs font-bold text-tk-navy transition hover:border-tk-blue hover:text-tk-blue">{PRODUCT_NAMES[product]}</a>)}
          </nav>}
        </div>
      </section>

      <div className="mx-auto max-w-7xl space-y-14 px-6 py-14 sm:py-16">
        {groups.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-tk-line bg-tk-mist p-12 text-center">
            <h2 className="text-xl font-bold text-tk-navy">Chưa có tài liệu hướng dẫn</h2>
            <p className="mt-2 text-sm text-tk-muted">Tài liệu thêm tại mục <strong>HDSD Phổ thông</strong> trên Sota sẽ hiển thị tại đây.</p>
          </div>
        ) : groups.map(({ product, items }) => {
          const audiences = [...new Set(items.map((item) => item.audience))];
          return <section key={product} id={`guide-${product}`} className="scroll-mt-28 space-y-6">
            <header className="flex flex-wrap items-end justify-between gap-3 border-b border-tk-line pb-4">
              <h2 className="text-2xl sm:text-3xl font-extrabold text-tk-navy">{PRODUCT_NAMES[product]}</h2>
              <span className="text-xs font-semibold text-tk-muted">{items.length} tài liệu</span>
            </header>
            {audiences.map((audience) => <div key={audience} className="space-y-3">
              <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">{audience}</p>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3 data-content">
                {items.filter((item) => item.audience === audience).map((item) => <a key={item.id} href={item.href} target="_blank" rel="noopener noreferrer" className="group flex flex-col overflow-hidden rounded-2xl border border-tk-line bg-white transition hover:border-tk-blue/50 hover:shadow-lg">
                  {item.photo ? <span className="block h-40 overflow-hidden bg-tk-mist"><SafeImage src={item.photo} alt={item.title} className="h-full w-full object-cover transition-transform duration-500 group-hover:scale-105" loading="lazy" /></span> : null}
                  <span className="flex flex-1 items-start gap-4 p-5">
                    <span className={`grid h-11 w-11 shrink-0 place-items-center rounded-xl text-[10px] font-extrabold uppercase ${item.format === "Video" ? "bg-tk-red-soft text-tk-red" : "bg-tk-blue-soft text-tk-blue"}`}>{item.format}</span>
                    <span className="min-w-0 flex-1">
                      <strong className="block text-sm font-extrabold leading-snug text-tk-navy group-hover:text-tk-blue">{item.title}</strong>
                      {item.summary ? <small className="mt-1 block text-xs leading-relaxed text-tk-muted line-clamp-2">{item.summary}</small> : null}
                    </span>
                    <span className="shrink-0 text-lg font-bold text-tk-blue" aria-hidden="true">↗</span>
                  </span>
                </a>)}
              </div>
            </div>)}
          </section>;
        })}
      </div>
    </main>
    <SiteFooter />
  </>;
}

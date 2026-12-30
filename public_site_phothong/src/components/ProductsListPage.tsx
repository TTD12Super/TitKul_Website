import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import type { PublicProduct } from "@/lib/publicApi";
import { buildProductCards } from "@/lib/productCatalog";

export function ProductsListPage({ products }: { products: PublicProduct[] }) {
  const cards = buildProductCards(products);
  return (
    <>
      <RebuildHeader compact />
      <main data-view="products" className="bg-white">
        <section className="bg-white tk-dot-light border-b border-tk-line py-16 lg:py-20">
          <div className="max-w-7xl mx-auto px-6">
            <p className="text-xs font-bold uppercase tracking-[0.16em] text-tk-blue mb-3">Giải Pháp TITKUL</p>
            <h1 className="tk-hero-title text-4xl sm:text-5xl font-extrabold text-tk-navy max-w-3xl">Hệ sinh thái <span className="tk-text-shimmer">4 nền tảng số</span></h1>
            <p className="text-tk-muted mt-3 max-w-3xl leading-relaxed">PHẦN MỀM ỨNG DỤNG CHUYỂN ĐỔI SỐ TRƯỜNG HỌC</p>
          </div>
        </section>
        <section className="max-w-7xl mx-auto px-6 py-16 grid md:grid-cols-2 gap-7 data-content" aria-label="Danh sách sản phẩm">
          {cards.map((item, index) => (
            <article key={item.key} className={`tk-reveal is-in tk-tilt hover:shadow-xl transition flex flex-col ${item.key === "website" ? "tk-beam-card shadow-sm" : "rounded-2xl border border-tk-line bg-white p-7 shadow-sm"}`}>
              <div className="rounded-[18px] bg-white p-7 flex flex-col h-full">
                <div className="h-56 rounded-xl bg-tk-mist border border-slate-100 p-3 flex items-center justify-center gap-4 mb-5 overflow-hidden">
                  {item.images.slice(0, item.key === "website" ? 1 : 2).map((image) => <img key={image} src={image} alt={item.title} className="h-full w-auto max-w-[48%] object-contain rounded-lg shadow-sm" loading="lazy" />)}
                </div>
                <span className={`text-[11px] font-bold uppercase tracking-widest ${item.key === "h2school" ? "text-tk-red" : "text-tk-blue"}`}>{String(index + 1).padStart(2, "0")} · {item.badge}</span>
                <h2 className="text-2xl font-extrabold text-tk-navy mt-1">{item.title}</h2>
                <p className="text-sm text-tk-muted mt-2 mb-5 flex-1 leading-relaxed">{item.description}</p>
                <a href={item.href} className={`self-start px-5 py-2.5 rounded-full text-white text-sm font-bold transition ${item.key === "h2school" ? "bg-tk-red hover:bg-tk-navy" : "bg-tk-blue hover:bg-tk-blue-dark"}`}>Xem trang giới thiệu →</a>
              </div>
            </article>
          ))}
        </section>
      </main>
      <SiteFooter />
    </>
  );
}

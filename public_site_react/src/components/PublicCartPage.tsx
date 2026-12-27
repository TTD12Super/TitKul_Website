import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";

export function PublicCartPage() {
  return <>
    <RebuildHeader />
    <main data-view="cart" className="bg-white overflow-x-clip">
      <section className="max-w-7xl mx-auto px-6 py-12 sm:py-16">
        <div className="rounded-3xl border border-tk-line bg-white p-8 sm:p-12 shadow-[0_12px_36px_rgba(7,27,67,0.07)] text-center">
          <span className="mx-auto grid h-16 w-16 place-items-center rounded-full bg-tk-red-soft text-tk-red" aria-hidden="true"><svg viewBox="0 0 24 24" className="h-8 w-8" fill="none" stroke="currentColor" strokeWidth="1.8"><path d="M3 4h2l2.2 10.3a2 2 0 0 0 2 1.6h8.1a2 2 0 0 0 1.9-1.4L21 8H6" /><circle cx="10" cy="20" r="1" /><circle cx="18" cy="20" r="1" /></svg></span>
          <h1 className="mt-5 text-2xl sm:text-3xl font-extrabold text-tk-navy">Không tồn tại sản phẩm trong giỏ hàng</h1>
          <p className="mt-2 text-sm text-tk-muted">Giỏ hàng của bạn hiện đang trống.</p>
          <a href="/" className="mt-6 inline-flex items-center justify-center rounded-full border border-tk-blue px-6 py-3 text-sm font-bold uppercase text-tk-blue transition hover:bg-tk-blue hover:text-white">Về trang chủ</a>
        </div>
      </section>
    </main>
    <SiteFooter />
  </>;
}

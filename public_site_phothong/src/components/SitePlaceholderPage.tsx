import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { SITE_NAME } from "@/lib/site";

/** Empty page kept so the route structure matches the main website. Design later. */
export function SitePlaceholderPage({ title, description }: { title: string; description?: string }) {
  return <>
    <RebuildHeader />
    <main className="bg-white">
      <section className="border-b border-tk-line py-16 lg:py-20">
        <div className="max-w-7xl mx-auto px-6 text-center space-y-4">
          <span className="inline-flex px-3.5 py-1 rounded-full bg-tk-blue-soft text-tk-blue text-[11px] font-bold uppercase tracking-[0.16em]">{SITE_NAME}</span>
          <h1 className="text-4xl sm:text-5xl font-extrabold tracking-tight text-tk-navy">{title}</h1>
          {description ? <p className="text-tk-muted max-w-2xl mx-auto">{description}</p> : null}
        </div>
      </section>
      <div className="max-w-7xl mx-auto px-6 py-16">
        <div className="rounded-2xl border border-dashed border-tk-line bg-tk-mist p-12 text-center">
          <h2 className="text-xl font-bold text-tk-navy">Nội dung đang được cập nhật</h2>
        </div>
      </div>
    </main>
    <SiteFooter />
  </>;
}

"use client";

import { useEffect, useState } from "react";
import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { PUBLIC_NEWS_IMAGE_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicArticle } from "@/lib/publicApi";

type Story = { category: string; date: string; title: string; paragraphs: string[]; image: string; alt: string; caption: string; quote?: string; tags?: string[] };

const stories: Story[] = [
  {
    category: "Sự kiện cộng đồng", date: "10/10/2026 · Phường An Hội Tây",
    title: "Tham gia Ngày hội Chuyển đổi số Quốc gia tại địa phương",
    paragraphs: [
      "TITKUL vinh dự đồng hành và được ghi nhận tại Ngày hội Chuyển đổi số Phường An Hội Tây (TP.HCM). Đây là dịp kết nối trực tiếp giữa cơ quan địa phương, đơn vị công nghệ và các trường học trên địa bàn để trao đổi về mục tiêu ứng dụng dữ liệu số thực chất, lấy sự thuận tiện của người dùng làm trọng tâm.",
      "Thông qua hoạt động gặp gỡ trực tiếp trên sân khấu và khu vực kết nối đại biểu, đội ngũ TITKUL lắng nghe thêm nhiều góc nhìn về việc triển khai công nghệ đồng bộ giữa gia đình, nhà trường và chính quyền cơ sở.",
    ],
    image: "/assets/images/titkul/practical/digital-transformation-event.png", alt: "Ngày hội Chuyển đổi số Phường An Hội Tây", caption: "TITKUL tham gia Ngày hội Chuyển đổi số Phường An Hội Tây (10/10/2026)",
  },
  {
    category: "Tại sân trường", date: "Ngày hội STEM & Sáng tạo",
    title: "Trình diễn trực tiếp & lắng nghe góp ý từ thầy cô ngay tại trường",
    paragraphs: [
      "Trong không gian ngày hội STEM và Sáng tạo tại trường học, nhân sự TITKUL trực tiếp cầm máy, hướng dẫn Ban Giám Hiệu và giáo viên thao tác thử nghiệm. Từng câu hỏi thực tế về quy trình buổi sáng, giờ đón trẻ, thao tác quét thẻ hay trải nghiệm phụ huynh đều được ghi nhận ngay tại chỗ.",
      "Những góp ý thẳng thắn từ các buổi demo trực tiếp giúp đội ngũ kỹ thuật tối ưu lại từng bước thao tác để công cụ trở nên dễ hiểu, gần gũi với cả thầy cô bận rộn và phụ huynh ở nhiều độ tuổi khác nhau.",
    ],
    image: "/assets/images/titkul/practical/school-solution-demo.png", alt: "Trình diễn tại sân trường", caption: "Đội ngũ TITKUL hướng dẫn trải nghiệm trực tiếp tại ngày hội STEM trong trường học",
    quote: "Chỉ khi đứng trực tiếp ở sân trường, trò chuyện cùng thầy cô và quan sát nhịp vận hành thật thì giải pháp mới thật sự dễ dùng.",
  },
  {
    category: "Tập huấn Offline", date: "Đào tạo trực tiếp tại đơn vị",
    title: "Cầm tay chỉ việc cùng tập thể giáo viên trong từng buổi tập huấn",
    paragraphs: [
      "Thay vì chỉ gửi tài liệu hướng dẫn từ xa, đội ngũ kỹ thuật và triển khai TITKUL đến tận phòng họp của từng trường để tổ chức tập huấn trực tiếp, giải đáp thắc mắc và cùng thầy cô làm quen từng bước trước khi áp dụng chính thức.",
      "Nội dung buổi tập huấn luôn được điều chỉnh sát với vai trò của từng nhóm người dùng — từ Ban Giám Hiệu cần theo dõi tổng hợp, giáo viên cần thao tác nhanh trong giờ học đến bộ phận bán trú cần cập nhật thông tin thực đơn hàng ngày.",
    ],
    image: "/assets/images/titkul/practical/school-training.png", alt: "Buổi tập huấn giáo viên trực tiếp", caption: "Buổi tập huấn trực tiếp cùng tập thể giáo viên tại trường",
    tags: ["Khảo sát thực tế", "Tập huấn trực tiếp", "Hỗ trợ sau triển khai"],
  },
  {
    category: "Gian hàng lưu động", date: "Chương trình cộng đồng TP.HCM",
    title: "Gian hàng trải nghiệm ngoài trời cùng đoàn thể & phụ huynh",
    paragraphs: [
      "Đội ngũ trẻ của TITKUL chủ động mang các mô hình trưng bày trực quan tới các chương trình cộng đồng tại TP.HCM, giới thiệu cách ứng dụng công nghệ vào môi trường học đường một cách gần gũi, dễ tiếp cận với mọi lứa tuổi.",
      "Tại đây, phụ huynh và khách tham quan có thể đặt câu hỏi trực tiếp, xem mô hình kiosk, bảng giới thiệu và trao đổi cởi mở về những trăn trở thường gặp trong quá trình phối hợp giữa gia đình và nhà trường.",
    ],
    image: "/assets/images/titkul/practical/titkul-solutions-booth.png", alt: "Gian hàng ngoài trời TITKUL", caption: "Gian hàng trải nghiệm thực tế của TITKUL tại chương trình cộng đồng TP.HCM",
  },
  {
    category: "Đối tác & Đại biểu", date: "Phối hợp hệ sinh thái số",
    title: "Đồng hành cùng đại biểu, nhà quản lý và các đối tác công nghệ",
    paragraphs: [
      "Quá trình chuyển đổi số đòi hỏi sự phối hợp giữa nhiều đơn vị. TITKUL thường xuyên hiện diện tại các gian hàng liên kết cùng các đối tác viễn thông, chữ ký số (như VNPT SmartCA xuất hiện trong ảnh sự kiện) và đại diện các đơn vị giáo dục để mở rộng khả năng kết nối đồng bộ.",
      "Sự hợp tác cởi mở giữa nhiều đơn vị giúp nhà trường tiếp cận một hệ sinh thái liền mạch hơn, từ hạ tầng kết nối, xác thực số đến công cụ phục vụ quản lý và tương tác phụ huynh.",
    ],
    image: "/assets/images/titkul/practical/titkul-display-team.png", alt: "Gặp gỡ đại biểu và đối tác", caption: "TITKUL kết nối cùng đại biểu và đối tác công nghệ tại gian hàng Chuyển đổi số",
  },
  {
    category: "Triển lãm chuyên ngành", date: "Khách tham quan trải nghiệm trực tiếp",
    title: "Gặp gỡ khách hàng & giáo viên tại không gian triển lãm TITKUL",
    paragraphs: [
      "Tại gian hàng trưng bày của Công ty Cổ phần TITKUL, phụ huynh, học sinh và cán bộ quản lý có thể trực tiếp trải nghiệm tương tác tại quầy và trao đổi bài toán thực tế ngay cùng đội ngũ kỹ thuật của chúng tôi.",
      "Mỗi cuộc trò chuyện tại gian hàng là một dữ liệu quý giá giúp TITKUL hiểu sâu hơn đặc thù riêng giữa trường mầm non, trường tiểu học và khối trung học, từ đó tinh chỉnh trải nghiệm phù hợp hơn cho từng cấp học.",
    ],
    image: "/assets/images/titkul/dangky-side.webp", alt: "Gian hàng triển lãm Công ty Cổ phần TITKUL", caption: "Khách tham quan trải nghiệm trực tiếp tại gian hàng triển lãm Công ty Cổ phần TITKUL",
  },
];

const gallery = [
  ["/assets/images/titkul/practical/digital-transformation-event.png", "Sự kiện chuyển đổi số", "Ngày hội Chuyển đổi số · 10/10/2026", "Ngày hội Chuyển đổi số Phường An Hội Tây (10/10/2026)"],
  ["/assets/images/titkul/practical/school-solution-demo.png", "Demo tại sân trường", "Trải nghiệm thực tế tại sân trường", "Trình diễn trực tiếp tại ngày hội STEM & Sáng tạo trong trường học"],
  ["/assets/images/titkul/practical/school-training.png", "Tập huấn giáo viên", "Tập huấn trực tiếp cùng giáo viên", "Buổi tập huấn trực tiếp cùng tập thể giáo viên tại trường học"],
  ["/assets/images/titkul/practical/titkul-solutions-booth.png", "Gian hàng ngoài trời", "Gian hàng lưu động tại TP.HCM", "Gian hàng TITKUL tại chương trình cộng đồng TP.HCM"],
  ["/assets/images/titkul/practical/titkul-display-team.png", "Đội ngũ và đại biểu", "Gặp gỡ đại biểu & đối tác", "Chụp ảnh lưu niệm cùng đại biểu và đối tác tại sự kiện"],
  ["/assets/images/titkul/dangky-side.webp", "Gian hàng triển lãm", "Triển lãm & trải nghiệm trực tiếp", "Gian hàng triển lãm Công ty Cổ phần TITKUL"],
] as const;

export function CaseStudyPage({ cases }: { cases: PublicArticle[] }) {
  const [lightbox, setLightbox] = useState<number | null>(null);
  const allPhotos = [...stories.map((story) => ({ image: story.image, caption: story.caption })), ...gallery.map(([image, , , caption]) => ({ image, caption }))];

  useEffect(() => {
    if (lightbox === null) return;
    const closeOnEscape = (event: KeyboardEvent) => { if (event.key === "Escape") setLightbox(null); };
    document.body.classList.add("site-modal-open");
    window.addEventListener("keydown", closeOnEscape);
    return () => window.removeEventListener("keydown", closeOnEscape);
  }, [lightbox]);

  useEffect(() => {
    if (lightbox === null) document.body.classList.remove("site-modal-open");
  }, [lightbox]);

  return <>
    <RebuildHeader />
    <main data-view="casestudy" className="bg-white overflow-x-clip">
      <section className="relative overflow-hidden bg-white tk-dot-light border-b border-tk-line py-20 lg:py-24">
        <div className="absolute -right-24 -top-24 w-96 h-96 rounded-full border border-dashed border-tk-blue/20 tk-spin-slow pointer-events-none" />
        <div className="relative z-10 max-w-7xl mx-auto px-6 grid lg:grid-cols-12 gap-12 items-center">
          <div className="lg:col-span-7 space-y-5"><span className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-tk-red-soft text-tk-red text-[11px] font-bold uppercase tracking-[0.16em]"><span className="w-1.5 h-1.5 rounded-full bg-tk-red animate-pulse" />Thực Tế Đồng Hành &amp; Sự Kiện Offline</span>
            <h1 className="tk-hero-title text-4xl sm:text-5xl lg:text-[54px] font-extrabold tracking-tight text-tk-navy leading-[1.08]">Hành trình TITKUL <span className="tk-text-shimmer">bước vào thực tế</span> cùng nhà trường &amp; cộng đồng</h1>
            <p className="text-base sm:text-lg text-tk-muted leading-relaxed max-w-2xl">Trang này ghi lại những buổi làm việc trực tiếp, tập huấn giáo viên, gian hàng trải nghiệm và sự kiện chuyển đổi số mà đội ngũ TITKUL đã trực tiếp tham gia cùng các đơn vị, nhà trường và đối tác.</p>
            <div className="flex flex-wrap gap-3 pt-2"><a href="#cs-offline-stories" className="px-6 py-3 rounded-full bg-tk-blue text-white text-sm font-bold shadow-md hover:bg-tk-blue-dark transition">Xem hoạt động offline ↓</a><a href="#cs-gallery" className="px-6 py-3 rounded-full border border-tk-line text-tk-navy text-sm font-bold hover:border-tk-red transition">Thư viện ảnh thực tế</a></div>
          </div>
          <div className="lg:col-span-5 relative"><div className="tk-beam-card shadow-[0_24px_60px_rgba(7,27,67,0.12)]"><div className="rounded-[18px] overflow-hidden bg-white p-2"><SafeImage src="/assets/images/titkul/practical/digital-transformation-event.png" fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK} alt="TITKUL tại Ngày hội Chuyển đổi số Phường An Hội Tây" className="w-full h-[290px] object-cover rounded-[12px]" /><div className="px-3 py-3 flex items-center justify-between text-xs"><span className="font-bold text-tk-navy">Ngày hội Chuyển đổi số · 10/10/2026</span><span className="text-tk-red font-bold">TP.HCM</span></div></div></div></div>
        </div>
      </section>

      <section className="border-b border-tk-line bg-tk-mist py-10"><div className="max-w-7xl mx-auto px-6 grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
        {[["01 · Sự kiện địa phương", "Ngày hội Chuyển đổi số", "Tham gia trực tiếp cùng chính quyền, đơn vị và cộng đồng tại TP.HCM."], ["02 · Trực tiếp tại trường", "Tập huấn & đồng hành", "Tổ chức buổi hướng dẫn và trao đổi nghiệp vụ cùng tập thể giáo viên."], ["03 · Gian hàng trải nghiệm", "Trình diễn thiết bị thực tế", "Mời Ban Giám Hiệu, thầy cô và khách tham quan trực tiếp thao tác tại chỗ."], ["04 · Kết nối đối tác", "Phối hợp hệ sinh thái", "Giao lưu cùng các đơn vị công nghệ và tổ chức giáo dục trong các hội thảo."]].map(([eyebrow, title, description], index) => <article key={title} className="bg-white rounded-2xl p-6 border border-tk-line"><span className={`text-xs font-bold uppercase tracking-widest ${index % 2 ? "text-tk-red" : "text-tk-blue"}`}>{eyebrow}</span><h2 className="text-base font-extrabold text-tk-navy mt-2">{title}</h2><p className="text-xs text-tk-muted mt-1">{description}</p></article>)}
      </div></section>

      <section id="cs-offline-stories" className="max-w-7xl mx-auto px-6 py-24 space-y-24 data-content">
        <header className="tk-reveal text-center max-w-3xl mx-auto space-y-3"><p className="text-[11px] font-bold uppercase tracking-[0.18em] text-tk-blue">Nhật Ký Hợp Tác &amp; Offline</p><h2 className="tk-sec-title text-3xl sm:text-4xl lg:text-5xl font-extrabold text-tk-navy">Những buổi gặp gỡ ngoài đời thực</h2><p className="text-tk-muted leading-relaxed">Mỗi sự kiện và chuyến làm việc trực tiếp giúp TITKUL lắng nghe rõ hơn nhu cầu thực tế của nhà trường, giáo viên và phụ huynh. Thay vì chỉ dừng lại ở phần mềm trực tuyến, đội ngũ chúng tôi luôn chọn cách xuất hiện tận nơi để đồng hành, quan sát quy trình vận hành thật và tiếp thu phản hồi thẳng thắn từ người trực tiếp sử dụng.</p></header>
        {stories.map((story, index) => <article key={story.title} className="tk-reveal grid lg:grid-cols-12 gap-10 lg:gap-14 items-center">
          {index % 2 === 1 && <div className="lg:col-span-6 order-2 lg:order-1 space-y-5"><StoryCopy story={story} index={index} /></div>}
          <button type="button" data-lightbox={story.image} data-caption={story.caption} aria-label={`Phóng to ${story.caption}`} onClick={() => setLightbox(index)} className={`lg:col-span-6 group cursor-zoom-in text-left ${index % 2 === 1 ? "order-1 lg:order-2" : ""}`}><span className="block rounded-3xl overflow-hidden border border-tk-line bg-white p-2.5 shadow-[0_18px_48px_rgba(7,27,67,0.08)]"><SafeImage src={story.image} fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK} alt={story.alt} className="w-full h-[340px] object-cover rounded-2xl group-hover:scale-105 transition-transform duration-700" /></span></button>
          {index % 2 === 0 && <div className="lg:col-span-6 space-y-5"><StoryCopy story={story} index={index} /></div>}
        </article>)}
      </section>

      <section className="bg-tk-mist border-y border-tk-line py-20"><div className="max-w-7xl mx-auto px-6"><header className="tk-reveal text-center max-w-2xl mx-auto mb-14"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Quy Trình Đồng Hành Thực Tế</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Cách TITKUL hợp tác cùng một nhà trường</h2></header><div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">{[["Gặp gỡ & khảo sát", "Đến trực tiếp đơn vị để lắng nghe hiện trạng, mô hình hoạt động và nhu cầu ưu tiên."], ["Thống nhất lộ trình", "Xây dựng kế hoạch triển khai từng giai đoạn phù hợp với lịch năm học."], ["Tập huấn trực tiếp", "Tổ chức buổi hướng dẫn offline cho Ban Giám Hiệu, giáo viên và bộ phận phụ trách."], ["Hỗ trợ đồng hành", "Tiếp nhận phản hồi thực tế từ các buổi làm việc để liên tục hoàn thiện trải nghiệm."]].map(([title, description], index) => <article key={title} className="tk-reveal bg-white rounded-2xl p-7 border border-tk-line relative"><span className={`w-11 h-11 rounded-full ${index % 2 ? "bg-tk-red-soft text-tk-red" : "bg-tk-blue-soft text-tk-blue"} font-extrabold grid place-items-center mb-5`}>{String(index + 1).padStart(2, "0")}</span><h3 className="text-lg font-extrabold text-tk-navy mb-2">{title}</h3><p className="text-sm text-tk-muted leading-relaxed">{description}</p></article>)}</div></div></section>

      <section className="max-w-7xl mx-auto px-6 py-24"><header className="tk-reveal text-center max-w-3xl mx-auto mb-12 space-y-3"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Mạng Lưới Hợp Tác</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Các trường học &amp; đơn vị đã hợp tác</h2><p className="text-sm text-tk-muted">Cùng nhìn lại những câu chuyện triển khai và hoạt động đồng hành giữa TITKUL với các đơn vị giáo dục.</p></header>
        {cases.length ? <div className="case-story-grid data-content">{cases.map((item, index) => <a key={item.id} href={item.slug_vi ? `/${item.slug_vi}` : "/case-study"} className="case-story-card tk-reveal group"><span className="case-story-card__image"><SafeImage src={item.photo ? (/^(https?:)?\/\//i.test(item.photo) || item.photo.startsWith("/") ? item.photo : `/upload/news/${item.photo.split("/").map(encodeURIComponent).join("/")}`) : "/assets/images/titkul/practical/digital-transformation-event.png"} alt={item.title} loading="lazy" /><span>{String(index + 1).padStart(2, "0")}</span></span><div className="case-story-card__body"><p className="case-story-card__eyebrow">Câu chuyện TITKUL</p><h3>{item.title}</h3>{item.summary && <p className="case-story-card__description">{item.summary}</p>}<span className="case-story-card__link">Xem câu chuyện <span aria-hidden="true">↗</span></span></div></a>)}</div> : <div className="p-12 text-center rounded-2xl border border-dashed border-slate-300 bg-tk-mist"><h3 className="text-xl font-bold text-tk-navy">Chưa có dữ liệu trường hợp tác</h3><p className="text-sm text-tk-muted mt-1">Nội dung sẽ hiển thị tại đây khi được cập nhật.</p></div>}
      </section>

      <section id="cs-gallery" className="bg-tk-mist border-t border-tk-line py-24"><div className="max-w-7xl mx-auto px-6"><header className="tk-reveal flex flex-col sm:flex-row sm:items-end justify-between gap-4 mb-12"><div><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red mb-2">Thư Viện Hình Ảnh Thực Tế</p><h2 className="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Khoảnh khắc Offline cùng nhà trường</h2></div><span className="text-xs font-semibold text-tk-muted">Bấm vào từng ảnh để xem phóng to</span></header><div className="grid sm:grid-cols-2 lg:grid-cols-3 gap-5">{gallery.map(([image, alt, title, caption], index) => <button type="button" data-lightbox={image} data-caption={caption} key={image} aria-label={`Phóng to ${caption}`} onClick={() => setLightbox(stories.length + index)} className="group cursor-zoom-in rounded-2xl overflow-hidden bg-white border border-tk-line p-2 shadow-sm hover:shadow-xl transition text-left"><SafeImage src={image} fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK} alt={alt} className="w-full h-56 object-cover rounded-xl group-hover:scale-105 transition-transform duration-700" /><span className="block px-2 py-3 text-xs font-bold text-tk-navy">{title}</span></button>)}</div></div></section>

      <section className="bg-white border-t border-tk-line py-16"><div className="max-w-5xl mx-auto px-6 text-center space-y-5"><p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Hợp Tác Thực Tế</p><h2 className="text-3xl sm:text-4xl font-extrabold text-tk-navy">Mời đội ngũ TITKUL đến khảo sát trực tiếp tại trường bạn</h2><p className="text-tk-muted max-w-2xl mx-auto">Chúng tôi sẵn sàng sắp xếp lịch gặp gỡ, trao đổi trực tiếp và tổ chức buổi demo thực tế cùng Ban Giám Hiệu.</p><a href="/lien-he" className="inline-flex items-center gap-2 px-8 py-4 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm shadow-lg transition">Đặt lịch làm việc trực tiếp ↗</a></div></section>
    </main>
    {lightbox !== null && <div role="dialog" aria-modal="true" aria-label="Ảnh phóng to" onClick={(event) => { if (event.target === event.currentTarget) setLightbox(null); }} className="fixed inset-0 z-[210] flex items-center justify-center bg-tk-navy/80 backdrop-blur-md p-4 sm:p-6"><div className="relative max-w-5xl w-full rounded-3xl bg-white p-3 shadow-2xl"><button type="button" aria-label="Đóng ảnh" onClick={() => setLightbox(null)} className="absolute -top-3 -right-3 z-10 w-10 h-10 rounded-full bg-white text-tk-navy shadow-lg text-xl hover:bg-tk-red hover:text-white transition">×</button><SafeImage src={allPhotos[lightbox]?.image ?? PUBLIC_NEWS_IMAGE_FALLBACK} fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK} alt={allPhotos[lightbox]?.caption ?? ""} className="w-full max-h-[76vh] object-contain rounded-2xl bg-tk-mist" /><p className="px-3 pt-3 pb-1 text-center text-sm font-bold text-tk-navy">{allPhotos[lightbox]?.caption}</p></div></div>}
    <SiteFooter />
  </>;
}

function StoryCopy({ story, index }: { story: Story; index: number }) {
  return <><div className="flex flex-wrap items-center gap-3"><span className={`px-3 py-1 rounded-full ${index % 2 ? "bg-tk-red-soft text-tk-red" : "bg-tk-blue-soft text-tk-blue"} text-xs font-bold uppercase tracking-wider`}>{story.category}</span><span className="text-xs font-semibold text-tk-muted">{story.date}</span></div><h3 className="text-3xl font-extrabold text-tk-navy leading-tight">{story.title}</h3>{story.paragraphs.map((text, paragraphIndex) => <p key={paragraphIndex} className={`${paragraphIndex ? "text-sm" : ""} text-tk-muted leading-relaxed`}>{text}</p>)}{story.quote && <blockquote className="p-5 rounded-2xl bg-tk-mist border-l-4 border-tk-red text-sm text-tk-navy leading-relaxed italic">“{story.quote}”</blockquote>}{story.tags && <div className="flex flex-wrap gap-2">{story.tags.map((tag) => <span key={tag} className="px-3.5 py-1.5 rounded-full bg-white border border-tk-line text-xs font-bold text-tk-navy">{tag}</span>)}</div>}{index === 0 && <div className="grid sm:grid-cols-2 gap-4 pt-2"><div className="p-4 rounded-xl bg-tk-mist border border-tk-line"><span className="text-[10px] font-bold uppercase tracking-widest text-tk-blue">Hoạt động chính</span><p className="text-sm font-semibold text-tk-navy mt-1">Trao đổi mô hình chuyển đổi số &amp; nhận giấy ghi nhận đồng hành</p></div><div className="p-4 rounded-xl bg-tk-mist border border-tk-line"><span className="text-[10px] font-bold uppercase tracking-widest text-tk-red">Ý nghĩa</span><p className="text-sm font-semibold text-tk-navy mt-1">Gắn kết công nghệ với nhu cầu quản lý thực tế tại cơ sở</p></div></div>}</>;
}

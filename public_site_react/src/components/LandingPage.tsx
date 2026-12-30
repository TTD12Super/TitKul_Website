"use client";

import { useEffect, useState, type CSSProperties, type MouseEvent } from "react";
import { LandingHeader } from "./LandingHeader";
import { SiteFooter } from "./SiteFooter";
import { PublicContactFloat } from "./PublicContactFloat";
import { PUBLIC_NEWS_IMAGE_FALLBACK, PUBLIC_PRODUCT_IMAGE_FALLBACK, PUBLIC_PRODUCT_MEDIA_FALLBACK, SafeImage } from "./SafeImage";
import type { PublicSiteConfig } from "@/lib/publicApi";

const practicalImages = [
  { src: "/assets/images/titkul/practical/digital-transformation-event.png", alt: "Hoạt động chuyển đổi số tại trường học" },
  { src: "/assets/images/titkul/practical/school-solution-demo.png", alt: "Trình diễn giải pháp tại trường học" },
  { src: "/assets/images/titkul/practical/school-training.png", alt: "Tập huấn sử dụng cùng giáo viên" },
  { src: "/assets/images/titkul/practical/titkul-solutions-booth.png", alt: "Gian hàng trải nghiệm giải pháp TITKUL" },
  { src: "/assets/images/titkul/practical/titkul-display-team.png", alt: "Đội ngũ TITKUL tại sự kiện" },
];

const productSlides = [
  {
    brand: "HDSchool",
    category: "DÀNH CHO TIỂU HỌC · THCS · THPT",
    description: "HDSchool hỗ trợ nhà trường số hóa hoạt động quản lý và học tập, kết nối Ban giám hiệu, giáo viên, học sinh, phụ huynh và cơ quan quản lý giáo dục.",
    benefits: ["Quản lý nhà trường, đào tạo, lớp học và học sinh", "Theo dõi điểm danh, nghỉ phép và hoạt động bán trú", "Quản lý bảng điểm, thời khóa biểu và sổ liên lạc điện tử", "Thông báo, học phí và họp trực tuyến"],
    logo: "/assets/images/titkul/section-4/hd-school/hd-school-logo.webp",
    images: ["/assets/images/titkul/section-4/hd-school/hd-school-01.jpeg", "assets/images/titkul/section-4/hd-school/hd-school-02.webp"],
    alt: "Giao diện HDSchool",
  },
  {
    brand: "H2School",
    category: "DÀNH CHO TRƯỜNG MẦM NON",
    description: "H2School hỗ trợ trường mầm non quản lý công việc hằng ngày và theo dõi thông tin của trẻ trên một nền tảng số.",
    benefits: ["Kế hoạch giảng dạy, thời khóa biểu và chuyên cần", "Quản lý bán trú, thực đơn và thông tin học phí", "Sổ bé ngoan, nhận xét và theo dõi chỉ số BMI", "Xét duyệt nghỉ phép, thông báo và họp trực tuyến"],
    logo: "",
    images: ["/assets/images/titkul/section-4/h2school/h2school-landing-01.png", "/assets/images/titkul/section-4/h2school/h2school-landing-02.png"],
    alt: "Giao diện H2School",
  },
  {
    brand: "MiniApp",
    category: "DÀNH CHO PHỤ HUYNH TRÊN ĐIỆN THOẠI",
    description: "MiniApp đưa những thông tin phụ huynh thường cần theo dõi lên giao diện điện thoại dễ tiếp cận.",
    benefits: ["Tình trạng điểm danh và thông tin ăn sáng, bán trú", "Cân nặng, chiều cao và biểu đồ BMI theo các mốc", "Sổ bé ngoan, nhận xét và hoạt động theo tuần", "Thực đơn, thông báo, biểu phí và đơn xin nghỉ phép"],
    logo: "",
    images: ["/assets/images/titkul/section-4/miniapp/miniapp-new-01.webp", "/assets/images/titkul/section-4/miniapp/miniapp-new-02.png"],
    alt: "Giao diện MiniApp",
  },
  {
    brand: "Nền tảng web",
    category: "DÀNH CHO BAN GIÁM HIỆU VÀ GIÁO VIÊN",
    description: "Website quản lý trường học TITKUL là không gian làm việc trên máy tính dành cho nhà trường.",
    benefits: ["Quản lý hồ sơ học sinh, giáo viên, lớp học và nhân sự", "Theo dõi điểm danh theo ngày, lớp hoặc trạng thái", "Soạn kế hoạch giảng dạy và theo dõi tiến độ xét duyệt", "Theo dõi các mục cần xử lý trong vận hành nhà trường"],
    logo: "",
    images: ["/assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg"],
    alt: "Website quản lý trường học TITKUL",
  },
];

function openSchoolLevel(event: MouseEvent<HTMLAnchorElement>) {
  const link = event.currentTarget;
  if (
    event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey ||
    window.matchMedia("(prefers-reduced-motion: reduce)").matches ||
    typeof link.animate !== "function"
  ) return;

  event.preventDefault();
  link.dataset.pressed = "true";
  const bounce = link.animate(
    [
      { transform: "translateY(2px) scale(0.95)", offset: 0 },
      { transform: "translateY(-8px) scale(1.05)", offset: 0.55 },
      { transform: "translateY(0) scale(1)", offset: 1 },
    ],
    { duration: 290, easing: "ease-in-out" },
  );
  void bounce.finished.then(() => {
    delete link.dataset.pressed;
    window.location.assign(link.href);
  }, () => {
    delete link.dataset.pressed;
  });
}

function LandingHero({ preschoolUrl }: { preschoolUrl?: string }) {
  return (
    <section className="tk-home-hero" id="tk-home-hero" aria-labelledby="tk-home-hero-title">
      <div className="tk-home-hero__glow" aria-hidden="true" />
      <div className="tk-home-hero__inner">
        <div className="tk-home-hero__copy">
          <h1 id="tk-home-hero-title">Kiến tạo giải pháp số<span>cho giáo dục hiện đại</span></h1>
          <p className="tk-home-hero__description">Công ty Cổ Phần Titkul được thành lập năm 2020, chuyên về nghiên cứu &amp; sản xuất phần mềm ứng dụng trí tuệ nhân tạo phục vụ chuyển đổi số cho cơ quan, ban ngành và hệ thống quản lý trường học thông minh kết nối CSDL dùng chung của Sở GD &amp; ĐT Tp.HCM.</p>
          <p className="tk-home-hero__support"><span aria-hidden="true">✓</span>Quản lý trường học thông minh từ Mầm Non, Tiểu học đến THPT</p>
          <nav className="tk-home-hero__site-links" aria-labelledby="tk-home-hero-site-question">
            <p id="tk-home-hero-site-question">Bạn quan tâm đến nội dung nào?</p>
            <a
              className="tk-home-hero__site-link tk-home-hero__site-link--main"
              href="/trang-chu"
              onClick={openSchoolLevel}
            >
              <span className="tk-home-hero__site-icon" aria-hidden="true">
                <svg width="14" height="14" viewBox="0 0 16 16" fill="none" stroke="currentColor" strokeWidth="1.45" strokeLinecap="round">
                  <rect x="1.5" y="2.5" width="13" height="11" rx="2" />
                  <path d="M2 6h12M4.5 4.3h.1M7 4.3h.1" />
                </svg>
              </span>
              <span>Tổng quan</span>
              <span className="tk-home-hero__site-arrow" aria-hidden="true">→</span>
            </a>
            {preschoolUrl ? (
              <a
                className="tk-home-hero__site-link tk-home-hero__site-link--preschool"
                href={preschoolUrl}
                onClick={openSchoolLevel}
              >
                <span className="tk-home-hero__site-icon" aria-hidden="true">🌱</span>
                <span>Mầm non</span>
                <span className="tk-home-hero__site-arrow" aria-hidden="true">→</span>
              </a>
            ) : null}
          </nav>
        </div>
        <div className="tk-home-hero__visual">
          <div className="tk-home-dashboard-frame"><div className="tk-home-dashboard-bar" aria-hidden="true"><span className="tk-home-dashboard-dots"><i /><i /><i /></span></div>
            <figure className="tk-home-dashboard-image"><SafeImage src="/assets/images/titkul/section-4/website-quan-ly-truong-hoc/website-new-03.jpeg" fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt="Giao diện đăng nhập Website quản lý trường học TITKUL" width="1024" height="594" fetchPriority="high" /><figcaption className="tk-home-dashboard-caption">Website quản lý trường học</figcaption></figure>
          </div>
        </div>
      </div>
    </section>
  );
}

function Ecosystem() {
  const nodes = [
    ["GIÁO VIÊN · BAN GIÁM HIỆU (TRƯỜNG HỌC)", "Hỗ trợ công việc quản lý học sinh, giảng dạy, cập nhật thông tin và tương tác với phụ huynh."],
    ["HỌC SINH · PHỤ HUYNH", "Hỗ trợ theo dõi tình hình học tập, điểm danh, thực đơn, sức khỏe và thông báo từ nhà trường."],
    ["SỞ GIÁO DỤC VÀ ĐÀO TẠO", "Hỗ trợ kết nối và tổng hợp thông tin giáo dục theo phạm vi dữ liệu được chia sẻ."],
    ["ĐANG CẬP NHẬT", "Nội dung về nhóm đối tượng này sẽ được bổ sung."],
  ];
  return (
    <section className="tk-ecosystem tw:scroll-mt-20" id="ecosystem" aria-labelledby="tk-ecosystem-title">
      <div className="tk-ecosystem__ambient" aria-hidden="true" />
      <div className="tk-ecosystem__inner">
        <header className="tk-ecosystem__intro" data-eco-reveal><h2 id="tk-ecosystem-title"><span>Một hệ sinh thái số,</span><span>kết nối toàn trường học</span></h2><p className="tk-ecosystem__description">TITKUL kết nối bốn nhóm trong cộng đồng giáo dục, hỗ trợ nhà trường quản lý công việc và giúp gia đình theo dõi thông tin học tập của học sinh.</p><a className="tk-ecosystem__cta" href="#products">Tìm hiểu hệ giải pháp <span aria-hidden="true">→</span></a></header>
        <div className="tk-ecosystem__diagram" role="group" aria-label="Bốn nhóm trong hệ sinh thái giáo dục TITKUL">
          <svg className="tk-ecosystem__links" viewBox="0 0 1100 620" preserveAspectRatio="none" aria-hidden="true"><path data-eco-link="school" pathLength="1" d="M550 145 L550 220" /><path data-eco-link="family" pathLength="1" d="M286 278 C340 278 364 306 420 306" /><path data-eco-link="agency" pathLength="1" d="M814 278 C760 278 736 306 680 306" /><path data-eco-link="placeholder" pathLength="1" d="M550 475 L550 402" /></svg>
          <div className="tk-ecosystem__hub" data-eco-node="hub"><span className="tk-ecosystem__hub-orbit" aria-hidden="true" /><span className="tk-ecosystem__hub-brand"><SafeImage src="/assets/images/titkul/titkul-company-logo.png" fallbackSrc={PUBLIC_PRODUCT_IMAGE_FALLBACK} alt="" /></span><span className="tk-ecosystem__hub-caption">Kết nối cộng đồng học đường</span></div>
          {nodes.map(([title, description], index) => <article key={title} className={`tk-eco-node tk-eco-node--${["leadership", "family", "agency", "placeholder"][index]}`} data-eco-node={["school", "family", "agency", "placeholder"][index]} data-eco-reveal style={{ "--eco-delay": `${90 + index * 70}ms` } as CSSProperties}><span className="tk-eco-node__icon" aria-hidden="true">{["◉", "◎", "▤", "+"][index]}</span><div><h3>{title}</h3><p>{description}</p></div></article>)}
        </div>
      </div>
    </section>
  );
}

function PracticalSection() {
  const [index, setIndex] = useState(0);
  useEffect(() => {
    const timer = window.setInterval(() => setIndex((value) => (value + 1) % practicalImages.length), 5000);
    return () => window.clearInterval(timer);
  }, []);
  const image = practicalImages[index];
  return (
    <section className="tk-practical tw:scroll-mt-20" id="tk-practical" aria-labelledby="tk-practical-title">
      <div className="tk-practical__ambient" aria-hidden="true" /><div className="tk-practical__inner">
        <div className="tk-practical__layout"><div className="tk-practical__content">
          <header className="tk-practical__intro" data-practical-reveal><h2 id="tk-practical-title"><span>Công nghệ đồng hành cùng</span><span>những hoạt động mỗi ngày ở</span><span>trường học</span></h2><p className="tk-practical__description">TITKUL nghiên cứu và phát triển phần mềm, ứng dụng AI cùng các giải pháp chuyển đổi số phục vụ giáo dục. Các giải pháp hướng đến hỗ trợ nhà trường quản lý hoạt động, kết nối với gia đình và cung cấp thông tin thuận tiện hơn trong quá trình vận hành.</p></header>
          <div className="tk-practical__work-grid" aria-label="Các nhóm công việc TITKUL hỗ trợ">
            {["Quản lý hoạt động nhà trường", "Kết nối nhà trường với gia đình", "Theo dõi và chăm sóc học sinh", "Đồng hành triển khai thực tế"].map((title, item) => <article key={title} className="tk-practical-card" data-practical-reveal style={{ "--practical-delay": `${80 + item * 70}ms` } as CSSProperties}><span className={`tk-practical-card__icon${item % 2 ? " tk-practical-card__icon--red" : ""}`} aria-hidden="true">{["⌂", "◌", "◇", "▣"][item]}</span><div><h3>{title}</h3><p>{["Hỗ trợ số hóa và quản lý thông tin trường học, lớp học, nhân sự, học sinh, chuyên cần, học tập, bán trú và học phí.", "Hỗ trợ trao đổi thông tin giữa nhà trường, giáo viên và phụ huynh qua ứng dụng, MiniApp và các kênh thông báo.", "Hỗ trợ theo dõi thông tin học tập, chuyên cần, hoạt động bán trú và một số thông tin chăm sóc theo chức năng từng sản phẩm.", "Tập huấn và hỗ trợ đơn vị trong quá trình đưa giải pháp vào vận hành."][item]}</p></div></article>)}
          </div>
        </div>
        <div className="tk-practical__visual"><figure className="tk-practical-photo"><SafeImage className="tk-practical-photo--main" src={image.src} fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK} alt={image.alt} /><figcaption>{image.alt}</figcaption></figure><div className="tk-practical__controls" role="group" aria-label="Điều khiển ảnh hoạt động"><button type="button" aria-label="Ảnh trước" onClick={() => setIndex((value) => (value - 1 + practicalImages.length) % practicalImages.length)}>←</button><span>{String(index + 1).padStart(2, "0")} / {String(practicalImages.length).padStart(2, "0")}</span><button type="button" aria-label="Ảnh tiếp theo" onClick={() => setIndex((value) => (value + 1) % practicalImages.length)}>→</button></div><div className="tk-practical__thumbnails">{practicalImages.map((photo, item) => <button type="button" key={photo.src} aria-label={`Hiện ảnh ${item + 1}`} aria-pressed={item === index} onClick={() => setIndex(item)}><SafeImage src={photo.src} fallbackSrc={PUBLIC_NEWS_IMAGE_FALLBACK} alt="" /></button>)}</div></div>
      </div></div>
    </section>
  );
}

function ProductsSection() {
  const [productIndex, setProductIndex] = useState(0);
  const [imageIndex, setImageIndex] = useState(0);
  const product = productSlides[productIndex];
  const changeProduct = (step: number) => { setProductIndex((value) => (value + step + productSlides.length) % productSlides.length); setImageIndex(0); };
  return (
    <section className="tk-products tw:scroll-mt-20" id="products" aria-labelledby="tk-products-title">
      <div className="tk-products__ambient" aria-hidden="true" /><div className="tk-products__inner">
        <header className="tk-products__intro" data-products-reveal><p className="tk-products__eyebrow"><span aria-hidden="true" /> GIẢI PHÁP SỐ CỦA TITKUL</p><h2 id="tk-products-title">Các ứng dụng phần mềm</h2><p className="tk-products__description">Khám phá các sản phẩm kết nối gia đình với nhà trường và hỗ trợ công tác quản lý trong môi trường giáo dục.</p></header>
        <div className="tk-products__stage" data-products-root>
          <div className="tk-products__media" data-products-reveal><div className="tk-products__media-heading"><span className="tk-products__media-label">Giao diện sản phẩm</span><span className="tk-products__media-brand">{product.logo && <SafeImage src={product.logo} fallbackSrc={PUBLIC_PRODUCT_IMAGE_FALLBACK} alt={`Logo ${product.brand}`} width="44" height="44" />}<span>{product.brand}</span></span></div><figure className="tk-products__screen"><div className="tk-products__screen-inner"><SafeImage data-product-main-image src={product.images[imageIndex]} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt={product.alt} /></div><figcaption>{product.brand} · Giao diện {String(imageIndex + 1).padStart(2, "0")}</figcaption></figure><div className="tk-products__image-controls" role="group" aria-label="Điều khiển ảnh sản phẩm"><button className="tk-products__round-button" type="button" aria-label="Ảnh trước" onClick={() => setImageIndex((value) => (value - 1 + product.images.length) % product.images.length)}>←</button><span className="tk-products__image-count">{String(imageIndex + 1).padStart(2, "0")} / {String(product.images.length).padStart(2, "0")}</span><button className="tk-products__round-button" type="button" aria-label="Ảnh tiếp theo" onClick={() => setImageIndex((value) => (value + 1) % product.images.length)}>→</button></div><div className="tk-products__thumbnails" role="group" aria-label="Chọn ảnh sản phẩm">{product.images.map((src, item) => <button type="button" key={src} aria-label={`Hiện ảnh ${item + 1}`} aria-pressed={item === imageIndex} onClick={() => setImageIndex(item)}><SafeImage src={src} fallbackSrc={PUBLIC_PRODUCT_MEDIA_FALLBACK} alt="" /></button>)}</div></div>
          <div className="tk-products__details" data-products-reveal><div className="tk-products__product-controls"><span className="tk-products__product-controls-label">Khám phá sản phẩm</span><div className="tk-products__product-control-actions"><span className="tk-products__product-count">{String(productIndex + 1).padStart(2, "0")} / 04</span><button className="tk-products__round-button" type="button" aria-label="Sản phẩm trước" onClick={() => changeProduct(-1)}>←</button><button className="tk-products__round-button tk-products__round-button--primary" type="button" aria-label="Sản phẩm tiếp theo" onClick={() => changeProduct(1)}>→</button></div></div><div className="tk-products__copy" aria-live="polite"><p className="tk-products__category">{product.category}</p><h3>{product.brand === "HDSchool" ? "Quản lý thống nhất hoạt động khối phổ thông" : product.brand}</h3><p className="tk-products__summary">{product.description}</p><ul className="tk-products__benefits">{product.benefits.map((benefit) => <li key={benefit}>{benefit}</li>)}</ul><a className="tk-products__cta" href="/lien-he">Trao đổi về {product.brand} <span aria-hidden="true">→</span></a></div><p className="tk-products__note">Mỗi sản phẩm có giao diện và tiện ích phù hợp với nhu cầu sử dụng tại trường học.</p></div>
        </div>
      </div>
    </section>
  );
}

export function LandingPage({ contact, preschoolUrl }: { contact: PublicSiteConfig | null; preschoolUrl?: string }) {
  useEffect(() => {
    const sections = [
      [".tk-ecosystem", "tk-ecosystem--pending", "tk-ecosystem--visible", "[data-eco-reveal]"],
      [".tk-practical", "tk-practical--pending", "tk-practical--visible", "[data-practical-reveal]"],
      [".tk-products", "tk-products--pending", "tk-products--visible", "[data-products-reveal]"],
    ] as const;
    const observers: IntersectionObserver[] = [];
    for (const [selector, pending, visible, target] of sections) {
      const section = document.querySelector<HTMLElement>(selector);
      if (!section) continue;
      const nodes = Array.from(section.querySelectorAll<HTMLElement>(target));
      if (window.matchMedia("(prefers-reduced-motion: reduce)").matches || !("IntersectionObserver" in window)) {
        section.classList.add(visible);
        continue;
      }
      section.classList.add(pending);
      const observer = new IntersectionObserver((entries) => {
        if (!entries.some((entry) => entry.isIntersecting)) return;
        section.classList.remove(pending);
        section.classList.add(visible);
        observer.disconnect();
      }, { threshold: 0.16 });
      for (const node of nodes) observer.observe(node);
      observers.push(observer);
    }
    return () => observers.forEach((observer) => observer.disconnect());
  }, []);
  return <><LandingHeader /><main><LandingHero preschoolUrl={preschoolUrl} /><Ecosystem /><PracticalSection /><ProductsSection /></main><SiteFooter /><PublicContactFloat config={contact} /></>;
}

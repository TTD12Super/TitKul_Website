export function SiteFooter() {
  return (
    <footer className="site-footer">
      <div className="site-footer__accent" aria-hidden="true" />
      <div className="site-footer__cta max-w-7xl mx-auto px-6">
        <div className="site-footer__cta-copy"><h2>Cùng kiến tạo</h2><p>Đội ngũ TITKUL sẵn sàng lắng nghe nhu cầu và cùng bạn tìm hướng triển khai phù hợp.</p></div>
        <a className="site-footer__cta-button" href="/lien-he">Trao đổi với TITKUL <span aria-hidden="true">↗</span></a>
      </div>
      <div className="site-footer__main max-w-7xl mx-auto px-6">
        <section className="site-footer__identity">
          <a className="site-footer__brand" href="/" aria-label="TITKUL, về trang Landing Page"><img src="/assets/images/titkul/titkul-company-logo.png" alt="TITKUL" /></a>
          <p className="site-footer__statement">Công ty Cổ Phần Titkul — Nghiên cứu &amp; sản xuất phần mềm ứng dụng trí tuệ nhân tạo, hệ thống quản lý trường học thông minh và chuyển đổi số giáo dục, cơ quan, doanh nghiệp.</p>
          <p className="site-footer__address"><span>VĂN PHÒNG</span>572/14B Âu Cơ, Phường Bảy Hiền, Tp.HCM</p>
        </section>
        <nav className="site-footer__links" aria-label="Sản phẩm"><h2><span>01</span>Sản phẩm</h2><a href="/san-pham">Website Quản Lý Trường Học<span aria-hidden="true">↗</span></a><a href="/san-pham">HDSchool<span aria-hidden="true">↗</span></a><a href="/san-pham">H2School<span aria-hidden="true">↗</span></a><a href="/san-pham">Zalo MiniApp<span aria-hidden="true">↗</span></a></nav>
        <nav className="site-footer__links" aria-label="Khám phá"><h2><span>02</span>Khám phá</h2><a href="/huong-dan-su-dung">Hướng dẫn sử dụng<span aria-hidden="true">↗</span></a><a href="/case-study">Câu chuyện triển khai<span aria-hidden="true">↗</span></a><a href="/tin-tuc">Tin tức<span aria-hidden="true">↗</span></a><a href="/video">Thư viện video<span aria-hidden="true">↗</span></a></nav>
        <section className="site-footer__contact"><h2><span>03</span>Kết nối</h2><a href="tel:02877787972">(028) 7778.7972</a><a className="site-footer__hotline" href="tel:0942429989">Hotline · 094.242.9989</a><a href="mailto:kinhdoanh@titkul.com">kinhdoanh@titkul.com</a></section>
      </div>
      <div className="site-footer__bottom"><div className="max-w-7xl mx-auto px-6"><span>© {new Date().getFullYear()} Công ty Cổ phần TITKUL. All rights reserved.</span><span>Giải pháp chuyển đổi số thông minh</span></div></div>
    </footer>
  );
}

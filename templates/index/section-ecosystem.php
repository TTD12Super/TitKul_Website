<?php if (!defined('SOURCES')) die("Error"); ?>
<section class="tk-ecosystem tw:scroll-mt-20" id="ecosystem" aria-labelledby="tk-ecosystem-title">
    <div class="tk-ecosystem__ambient" aria-hidden="true"></div>
    <div class="tk-ecosystem__inner">
        <header class="tk-ecosystem__intro" data-eco-reveal>
            <h2 id="tk-ecosystem-title">
                <span>Một hệ sinh thái số,</span>
                <span>kết nối toàn trường học</span>
            </h2>
            <p class="tk-ecosystem__description">
                TITKUL kết nối bốn nhóm trong cộng đồng giáo dục, hỗ trợ nhà trường quản lý công việc và giúp gia đình theo dõi thông tin học tập của học sinh.
            </p>
            <a class="tk-ecosystem__cta tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/25 tw:focus-visible:ring-offset-2" href="#products">
                Tìm hiểu hệ giải pháp <span aria-hidden="true">→</span>
            </a>
        </header>

        <div class="tk-ecosystem__diagram" role="group" aria-label="Bốn nhóm trong hệ sinh thái giáo dục TITKUL">
            <svg class="tk-ecosystem__links" viewBox="0 0 1100 620" preserveAspectRatio="none" aria-hidden="true">
                <path data-eco-link="school" pathLength="1" d="M550 145 L550 220" />
                <path data-eco-link="family" pathLength="1" d="M286 278 C340 278 364 306 420 306" />
                <path data-eco-link="agency" pathLength="1" d="M814 278 C760 278 736 306 680 306" />
                <path data-eco-link="placeholder" pathLength="1" d="M550 475 L550 402" />
            </svg>

            <div class="tk-ecosystem__hub tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/25 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="hub" tabindex="0" aria-label="TITKUL, kết nối cộng đồng học đường">
                <span class="tk-ecosystem__hub-orbit" aria-hidden="true"></span>
                <span class="tk-ecosystem__hub-brand" aria-hidden="true"><img src="assets/images/titkul/titkul-company-logo.png" alt="" /></span>
                <span class="tk-ecosystem__hub-caption">Kết nối cộng đồng học đường</span>
            </div>

            <article class="tk-eco-node tk-eco-node--leadership tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="school" style="--eco-delay: 90ms" tabindex="0" aria-labelledby="tk-eco-school-title">
                <span class="tk-eco-node__icon" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><circle cx="12" cy="7" r="3.2"></circle><path d="M5.5 20v-1.4a6.5 6.5 0 0 1 13 0V20M10 13.9l2 2.1 2-2.1M10.7 16l-.7 4m3.3-4 .7 4"></path></svg></span>
                <div><h3 id="tk-eco-school-title">GIÁO VIÊN · BAN GIÁM HIỆU (TRƯỜNG HỌC)</h3><p>Hỗ trợ công việc quản lý học sinh, giảng dạy, cập nhật thông tin và tương tác với phụ huynh.</p></div>
            </article>

            <article class="tk-eco-node tk-eco-node--family tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="family" style="--eco-delay: 160ms" tabindex="0" aria-labelledby="tk-eco-family-title">
                <span class="tk-eco-node__icon tk-eco-node__icon--red" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><circle cx="9" cy="8" r="2.8"></circle><circle cx="17" cy="9" r="2.2"></circle><path d="M3.5 19v-1.2a5.5 5.5 0 0 1 11 0V19zm11-5.1a4.3 4.3 0 0 1 6 4V19h-4.5"></path></svg></span>
                <div><h3 id="tk-eco-family-title">HỌC SINH · PHỤ HUYNH</h3><p>Hỗ trợ theo dõi tình hình học tập, điểm danh, thực đơn, sức khỏe và thông báo từ nhà trường.</p></div>
            </article>

            <article class="tk-eco-node tk-eco-node--agency tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="agency" style="--eco-delay: 230ms" tabindex="0" aria-labelledby="tk-eco-agency-title">
                <span class="tk-eco-node__icon tk-eco-node__icon--red" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><path d="m2.5 8 9.5-4 9.5 4zM4 20h16M5.5 9.5V18m4-8.5V18m5-8.5V18m4-8.5V18M3 21h18"></path></svg></span>
                <div><h3 id="tk-eco-agency-title">SỞ GIÁO DỤC VÀ ĐÀO TẠO</h3><p>Hỗ trợ kết nối và tổng hợp thông tin giáo dục theo phạm vi dữ liệu được chia sẻ.</p></div>
            </article>

            <article class="tk-eco-node tk-eco-node--placeholder tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="placeholder" style="--eco-delay: 300ms" tabindex="0" aria-labelledby="tk-eco-placeholder-title">
                <span class="tk-eco-node__icon" aria-hidden="true"><svg viewBox="0 0 24 24" focusable="false"><path d="M12 5v14M5 12h14"></path></svg></span>
                <div><h3 id="tk-eco-placeholder-title">ĐANG CẬP NHẬT</h3><p>Nội dung về nhóm đối tượng này sẽ được bổ sung.</p></div>
            </article>
        </div>
    </div>

    <script>
    (function () {
        var section = document.querySelector('.tk-ecosystem');
        if (!section) return;

        var reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
        if (reducedMotion || !('IntersectionObserver' in window)) {
            section.classList.add('tk-ecosystem--visible');
        } else {
            section.classList.add('tk-ecosystem--pending');
            var revealObserver = new IntersectionObserver(function (entries) {
                if (!entries.some(function (entry) { return entry.isIntersecting; })) return;
                section.classList.remove('tk-ecosystem--pending');
                section.classList.add('tk-ecosystem--visible');
                revealObserver.disconnect();
            }, { threshold: 0.16 });
            revealObserver.observe(section);
        }

        section.querySelectorAll('[data-eco-node]').forEach(function (node) {
            var key = node.getAttribute('data-eco-node');
            var links = key === 'hub'
                ? section.querySelectorAll('[data-eco-link]')
                : section.querySelectorAll('[data-eco-link="' + key + '"]');

            function setActive(active) {
                links.forEach(function (link) { link.classList.toggle('is-active', active); });
            }

            node.addEventListener('pointerenter', function () { setActive(true); });
            node.addEventListener('pointerleave', function () { setActive(false); });
            node.addEventListener('focusin', function () { setActive(true); });
            node.addEventListener('focusout', function (event) {
                if (!node.contains(event.relatedTarget)) setActive(false);
            });
        });
    })();
    </script>
</section>

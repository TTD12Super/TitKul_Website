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
                TITKUL phát triển các giải pháp giúp nhà trường, giáo viên, phụ huynh và học sinh tương tác thuận tiện hơn, đồng thời hỗ trợ số hóa công tác quản lý và hoạt động giáo dục.
            </p>
            <a class="tk-ecosystem__cta tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/25 tw:focus-visible:ring-offset-2" href="#products">
                Tìm hiểu hệ giải pháp <span aria-hidden="true">→</span>
            </a>
        </header>

        <div class="tk-ecosystem__diagram" role="group" aria-label="Sơ đồ các nhóm trong hệ sinh thái giáo dục TITKUL">
            <svg class="tk-ecosystem__links" viewBox="0 0 1100 620" preserveAspectRatio="none" aria-hidden="true">
                <path data-eco-link="leadership" pathLength="1" d="M550 145 L550 220" />
                <path data-eco-link="teacher" pathLength="1" d="M286 278 C340 278 364 306 420 306" />
                <path data-eco-link="parent" pathLength="1" d="M814 278 C760 278 736 306 680 306" />
                <path data-eco-link="student" pathLength="1" d="M216 478 C292 425 369 438 455 402" />
                <path data-eco-link="agency" pathLength="1" d="M884 478 C808 425 731 438 645 402" />
            </svg>

            <div class="tk-ecosystem__hub tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/25 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="hub" tabindex="0" aria-label="TITKUL, kết nối cộng đồng học đường">
                <span class="tk-ecosystem__hub-orbit" aria-hidden="true"></span>
                <span class="tk-ecosystem__hub-brand" aria-hidden="true">
                    <img src="assets/images/titkul/titkul-company-logo.png" alt="" />
                </span>
                <span class="tk-ecosystem__hub-caption">Kết nối cộng đồng học đường</span>
            </div>

            <article class="tk-eco-node tk-eco-node--leadership tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="leadership" style="--eco-delay: 90ms" tabindex="0" aria-labelledby="tk-eco-leadership-title">
                <span class="tk-eco-node__icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" focusable="false"><circle cx="12" cy="7" r="3.2"></circle><path d="M5.5 20v-1.4a6.5 6.5 0 0 1 13 0V20M10 13.9l2 2.1 2-2.1M10.7 16l-.7 4m3.3-4 .7 4"></path></svg>
                </span>
                <div>
                    <h3 id="tk-eco-leadership-title">BAN GIÁM HIỆU</h3>
                    <p>Một góc nhìn tổng quan để theo dõi hoạt động, quản lý và nắm bắt thông tin nhà trường.</p>
                </div>
            </article>

            <article class="tk-eco-node tk-eco-node--teacher tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="teacher" style="--eco-delay: 160ms" tabindex="0" aria-labelledby="tk-eco-teacher-title">
                <span class="tk-eco-node__icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" focusable="false"><rect x="3" y="3.5" width="14" height="11" rx="1.5"></rect><path d="M7 19.5h6m-3-5v5m8-12.5h3v10h-7m2.2-5.8h.1"></path><circle cx="17.5" cy="13" r="1.4"></circle></svg>
                </span>
                <div>
                    <h3 id="tk-eco-teacher-title">GIÁO VIÊN</h3>
                    <p>Hỗ trợ công việc giảng dạy, cập nhật thông tin và tương tác với phụ huynh.</p>
                </div>
            </article>

            <article class="tk-eco-node tk-eco-node--parent tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="parent" style="--eco-delay: 230ms" tabindex="0" aria-labelledby="tk-eco-parent-title">
                <span class="tk-eco-node__icon tk-eco-node__icon--red" aria-hidden="true">
                    <svg viewBox="0 0 24 24" focusable="false"><circle cx="9" cy="8" r="2.8"></circle><circle cx="17" cy="9" r="2.2"></circle><path d="M3.5 19v-1.2a5.5 5.5 0 0 1 11 0V19zm11-5.1a4.3 4.3 0 0 1 6 4V19h-4.5"></path></svg>
                </span>
                <div>
                    <h3 id="tk-eco-parent-title">PHỤ HUYNH</h3>
                    <p>Thuận tiện theo dõi thông tin học tập, chuyên cần và các hoạt động của con.</p>
                </div>
            </article>

            <article class="tk-eco-node tk-eco-node--student tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="student" style="--eco-delay: 300ms" tabindex="0" aria-labelledby="tk-eco-student-title">
                <span class="tk-eco-node__icon" aria-hidden="true">
                    <svg viewBox="0 0 24 24" focusable="false"><path d="m2.5 8.3 9.5-4 9.5 4-9.5 4zM6 10v5.1c3.4 2.8 8.6 2.8 12 0V10m3.5-1.7v6"></path><circle cx="12" cy="17.2" r="2.1"></circle><path d="M7.8 21a4.2 4.2 0 0 1 8.4 0"></path></svg>
                </span>
                <div>
                    <h3 id="tk-eco-student-title">HỌC SINH</h3>
                    <p>Tiếp cận thông tin học tập và các hoạt động liên quan trong nhà trường.</p>
                </div>
            </article>

            <article class="tk-eco-node tk-eco-node--agency tw:focus-visible:ring-4 tw:focus-visible:ring-blue-600/20 tw:focus-visible:ring-offset-2" data-eco-reveal data-eco-node="agency" style="--eco-delay: 370ms" tabindex="0" aria-labelledby="tk-eco-agency-title">
                <span class="tk-eco-node__icon tk-eco-node__icon--red" aria-hidden="true">
                    <svg viewBox="0 0 24 24" focusable="false"><path d="m2.5 8 9.5-4 9.5 4zM4 20h16M5.5 9.5V18m4-8.5V18m5-8.5V18m4-8.5V18M3 21h18"></path></svg>
                </span>
                <div>
                    <h3 id="tk-eco-agency-title">CƠ QUAN QUẢN LÝ GIÁO DỤC</h3>
                    <p>Các giải pháp của TITKUL hướng đến kết nối với dữ liệu dùng chung của ngành giáo dục theo thông tin sản phẩm công bố.</p>
                </div>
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

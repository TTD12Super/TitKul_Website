<?php
$tk_recaptcha_active = !empty($config['googleAPI']['recaptcha']['active']);
$tk_recaptcha_sitekey = !empty($config['googleAPI']['recaptcha']['sitekey']) ? (string)$config['googleAPI']['recaptcha']['sitekey'] : '';
?>
<script>
(() => {
    const toggle = document.querySelector('.site-menu-toggle');
    const nav = document.querySelector('#site-nav');
    const header = document.querySelector('[data-site-header]');
    if (toggle && nav && header) {
        const close = () => {
            nav.classList.remove('is-open');
            toggle.setAttribute('aria-expanded', 'false');
            toggle.setAttribute('aria-label', 'Mở điều hướng');
            document.body.classList.remove('site-menu-open');
        };
        toggle.addEventListener('click', () => {
            const open = toggle.getAttribute('aria-expanded') !== 'true';
            toggle.setAttribute('aria-expanded', String(open));
            toggle.setAttribute('aria-label', open ? 'Đóng điều hướng' : 'Mở điều hướng');
            nav.classList.toggle('is-open', open);
            document.body.classList.toggle('site-menu-open', open);
        });
        nav.addEventListener('click', event => { if (event.target.closest('a')) close(); });
        document.addEventListener('keydown', event => { if (event.key === 'Escape') close(); });
        document.addEventListener('click', event => { if (!header.contains(event.target)) close(); });
    }

    const scrollBar = document.querySelector('#scrollBar');
    if (scrollBar) {
        let ticking = false;
        const updateScrollBar = () => {
            const max = document.documentElement.scrollHeight - window.innerHeight;
            scrollBar.style.width = `${max > 0 ? Math.min(100, (window.scrollY / max) * 100) : 0}%`;
            ticking = false;
        };
        window.addEventListener('scroll', () => {
            if (!ticking) {
                window.requestAnimationFrame(updateScrollBar);
                ticking = true;
            }
        }, { passive: true });
        updateScrollBar();
    }

    const revealItems = document.querySelectorAll('.tk-reveal, .home-role, .home-product, .home-story-card, .home-news-card, .editorial-card, .solution-card, .capability-card, .guide-card');
    if ('IntersectionObserver' in window && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        const observer = new IntersectionObserver(entries => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    entry.target.classList.add('is-visible');
                    entry.target.classList.add('is-in');
                    observer.unobserve(entry.target);
                }
            });
        }, { threshold: 0.12, rootMargin: '0px 0px -24px 0px' });
        revealItems.forEach(item => { item.classList.add('will-reveal'); observer.observe(item); });
    } else revealItems.forEach(item => { item.classList.add('is-visible', 'is-in'); });

    const pageRoutes = {
        home: '/',
        products: '/san-pham',
        product: '/san-pham',
        casestudy: '/case-study',
        static: '/gioi-thieu-titkul',
        news: '/tin-tuc',
        'news-detail': '/tin-tuc',
        video: '/video',
        contact: '/lien-he'
    };
    document.addEventListener('click', event => {
        const routeLink = event.target.closest('a[data-view-link]');
        if (!routeLink) return;
        const href = routeLink.getAttribute('href') || '';
        if (!href.startsWith('#')) return;
        const route = pageRoutes[routeLink.dataset.viewLink];
        if (!route) return;
        event.preventDefault();
        window.location.assign(route);
    });

    const cfOverlay = document.querySelector('#tkFeatOverlay');
    const cfSlides = Array.from(document.querySelectorAll('#cfStage .tk-cf-slide'));
    const cfDots = document.querySelector('#cfDots');
    let cfIndex = 0;
    if (cfDots && cfSlides.length) {
        cfDots.innerHTML = cfSlides.map((_, index) => `<button type="button" aria-label="Hiện ảnh ${index + 1}" data-cf-dot="${index}" class="h-2.5 w-2.5 rounded-full bg-white/55 transition cursor-pointer"></button>`).join('');
    }
    const updateCoverflow = index => {
        if (!cfSlides.length) return;
        cfIndex = (index + cfSlides.length) % cfSlides.length;
        const previous = (cfIndex - 1 + cfSlides.length) % cfSlides.length;
        const next = (cfIndex + 1) % cfSlides.length;
        cfSlides.forEach((slide, slideIndex) => {
            slide.classList.remove('is-active', 'is-prev', 'is-next');
            if (slideIndex === cfIndex) slide.classList.add('is-active');
            else if (slideIndex === previous) slide.classList.add('is-prev');
            else if (slideIndex === next) slide.classList.add('is-next');
        });
        cfDots?.querySelectorAll('button').forEach((dot, dotIndex) => {
            dot.className = 'h-2.5 rounded-full transition cursor-pointer ' + (dotIndex === cfIndex ? 'w-8 bg-tk-red' : 'w-2.5 bg-white/55 hover:bg-white');
        });
    };
    const showLayer = layer => {
        if (!layer) return;
        layer.classList.remove('hidden');
        layer.classList.add('flex');
        document.body.classList.add('site-modal-open');
    };
    const hideLayer = layer => {
        if (!layer) return;
        layer.classList.add('hidden');
        layer.classList.remove('flex');
        if (!document.querySelector('.fixed.flex[role="dialog"]')) document.body.classList.remove('site-modal-open');
    };
    const openCoverflow = index => { showLayer(cfOverlay); updateCoverflow(index || 0); };
    document.querySelector('#heroOpenCoverflow')?.addEventListener('click', () => openCoverflow(0));
    document.querySelectorAll('[data-open-cf]').forEach(button => button.addEventListener('click', () => openCoverflow(Number(button.dataset.openCf) || 0)));
    document.querySelector('#cfClose')?.addEventListener('click', () => hideLayer(cfOverlay));
    document.querySelector('#cfPrev')?.addEventListener('click', () => updateCoverflow(cfIndex - 1));
    document.querySelector('#cfNext')?.addEventListener('click', () => updateCoverflow(cfIndex + 1));
    cfDots?.addEventListener('click', event => {
        const dot = event.target.closest('[data-cf-dot]');
        if (dot) updateCoverflow(Number(dot.dataset.cfDot) || 0);
    });
    document.querySelector('#cfStage')?.addEventListener('click', event => {
        const slide = event.target.closest('.tk-cf-slide');
        if (slide?.classList.contains('is-prev')) updateCoverflow(cfIndex - 1);
        else if (slide?.classList.contains('is-next')) updateCoverflow(cfIndex + 1);
    });

    const photoModal = document.querySelector('#tkPhotoModal');
    const photoImage = document.querySelector('#photoImg');
    const photoCaption = document.querySelector('#photoCaption');
    document.addEventListener('click', event => {
        const image = event.target.closest('[data-lightbox]');
        if (!image || !photoModal || !photoImage) return;
        event.preventDefault();
        const source = image.dataset.lightbox || image.querySelector('img')?.currentSrc || '';
        photoImage.src = new URL(source, document.baseURI).href;
        photoImage.alt = image.dataset.caption || image.querySelector('img')?.alt || 'Ảnh TITKUL';
        if (photoCaption) photoCaption.textContent = image.dataset.caption || '';
        showLayer(photoModal);
    });
    document.querySelector('#photoClose')?.addEventListener('click', () => hideLayer(photoModal));

    const videoModal = document.querySelector('#tkVideoModal');
    const videoPlayer = document.querySelector('#tkVideoPlayer');
    const videoTitle = document.querySelector('#vidTitle');
    const videoPoster = document.querySelector('#vidImg');
    const posterMarkup = videoPlayer?.innerHTML || '';
    const openVideo = trigger => {
        if (!videoPlayer || !videoModal) return;
        const rawUrl = (trigger.dataset.videoUrl || '').trim();
        const poster = trigger.dataset.videoImg || '';
        const title = trigger.dataset.videoTitle || 'Video TITKUL';
        if (videoTitle) videoTitle.textContent = title;
        let embed = '';
        let match = rawUrl.match(/(?:youtu\.be\/|youtube(?:-nocookie)?\.com\/(?:watch\?.*v=|embed\/|shorts\/|live\/))([a-zA-Z0-9_-]{11})/);
        const driveMatch = rawUrl.match(/drive\.google\.com\/(?:file\/d\/|open\?id=)([a-zA-Z0-9_-]+)/i);
        if (!match && /^[a-zA-Z0-9_-]{11}$/.test(rawUrl)) match = [rawUrl, rawUrl];
        if (driveMatch) {
            const frame = document.createElement('iframe');
            frame.className = 'absolute inset-0 h-full w-full';
            frame.src = `https://drive.google.com/file/d/${encodeURIComponent(driveMatch[1])}/preview`;
            frame.title = title;
            frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
            frame.allowFullscreen = true;
            videoPlayer.replaceChildren(frame);
        } else if (match) {
            const frame = document.createElement('iframe');
            frame.className = 'absolute inset-0 h-full w-full';
            frame.src = `https://www.youtube-nocookie.com/embed/${encodeURIComponent(match[1])}?autoplay=1&rel=0`;
            frame.title = title;
            frame.allow = 'autoplay; encrypted-media; picture-in-picture; fullscreen';
            frame.allowFullscreen = true;
            videoPlayer.replaceChildren(frame);
        } else if (/\.(mp4|webm|ogg)(?:[?#]|$)/i.test(rawUrl)) {
            const video = document.createElement('video');
            video.className = 'absolute inset-0 h-full w-full bg-black object-contain';
            video.controls = true;
            video.autoplay = true;
            video.playsInline = true;
            video.src = new URL(rawUrl, document.baseURI).href;
            if (poster) video.poster = new URL(poster, document.baseURI).href;
            videoPlayer.replaceChildren(video);
        } else {
            videoPlayer.innerHTML = `<img id="vidImg" src="${poster.replace(/[&<>"']/g, '')}" alt="" class="w-full h-full object-cover"><div class="absolute inset-0 grid place-items-center bg-tk-navy/20"><span class="rounded-full bg-tk-red px-6 py-3 text-sm font-bold text-white">Video chưa khả dụng</span></div>`;
        }
        showLayer(videoModal);
    };
    document.addEventListener('click', event => {
        const trigger = event.target.closest('.tk-video-trigger');
        if (trigger) { event.preventDefault(); openVideo(trigger); return; }
        if (event.target.closest('#tkPhotoModal') === photoModal && event.target === photoModal) hideLayer(photoModal);
        if (event.target === videoModal) hideLayer(videoModal);
        if (event.target === cfOverlay) hideLayer(cfOverlay);
    });
    document.querySelector('#vidClose')?.addEventListener('click', () => {
        hideLayer(videoModal);
        if (videoPlayer) videoPlayer.innerHTML = posterMarkup;
    });
    videoModal?.addEventListener('click', event => {
        if (event.target === videoModal) {
            hideLayer(videoModal);
            if (videoPlayer) videoPlayer.innerHTML = posterMarkup;
        }
    });
    document.querySelector('#detailFaqs')?.addEventListener('click', event => {
        const button = event.target.closest('.tk-faq-btn');
        if (!button) return;
        const body = button.nextElementSibling;
        const icon = button.querySelector('.tk-faq-icon');
        const open = !body?.classList.contains('hidden');
        body?.classList.toggle('hidden', open);
        button.setAttribute('aria-expanded', String(!open));
        if (icon) icon.textContent = open ? '+' : '−';
    });
    if (!window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
        document.querySelectorAll('[data-tilt]').forEach(card => {
            card.addEventListener('pointermove', event => {
                const rect = card.getBoundingClientRect();
                const x = (event.clientX - rect.left) / rect.width;
                const y = (event.clientY - rect.top) / rect.height;
                card.style.transform = `perspective(1000px) rotateX(${((0.5 - y) * 5).toFixed(2)}deg) rotateY(${((x - 0.5) * 5).toFixed(2)}deg) translateY(-2px)`;
                card.style.setProperty('--mx', `${(x * 100).toFixed(1)}%`);
                card.style.setProperty('--my', `${(y * 100).toFixed(1)}%`);
            });
            card.addEventListener('pointerleave', () => { card.style.transform = ''; });
        });
    }
    document.addEventListener('keydown', event => {
        if (event.key === 'Escape') {
            hideLayer(cfOverlay); hideLayer(photoModal); hideLayer(videoModal);
            if (videoPlayer) videoPlayer.innerHTML = posterMarkup;
        } else if (cfOverlay && !cfOverlay.classList.contains('hidden')) {
            if (event.key === 'ArrowLeft') updateCoverflow(cfIndex - 1);
            if (event.key === 'ArrowRight') updateCoverflow(cfIndex + 1);
        }
    });

    const contactForm = document.querySelector('.validation-contact');
    const recaptchaField = document.querySelector('#recaptchaResponseContact');
    const recaptchaKey = <?= json_encode($tk_recaptcha_sitekey, JSON_HEX_TAG | JSON_HEX_AMP | JSON_HEX_APOS | JSON_HEX_QUOT) ?>;
    if (contactForm && recaptchaField && recaptchaKey && <?= $tk_recaptcha_active ? 'true' : 'false' ?>) {
        let resubmitting = false;
        contactForm.addEventListener('submit', event => {
            if (resubmitting || !window.grecaptcha || typeof window.grecaptcha.execute !== 'function') return;
            event.preventDefault();
            window.grecaptcha.ready(() => {
                window.grecaptcha.execute(recaptchaKey, { action: 'contact' }).then(token => {
                    recaptchaField.value = token;
                    resubmitting = true;
                    if (contactForm.requestSubmit) contactForm.requestSubmit(event.submitter || undefined);
                    else contactForm.submit();
                }).catch(() => {
                    contactForm.classList.add('form-captcha-error');
                });
            });
        });
    }
})();
</script>
<?php if ($tk_recaptcha_sitekey !== '') { ?>
    <script src="https://www.google.com/recaptcha/api.js" async defer></script>
    <?php if ($tk_recaptcha_active) { ?>
        <script src="https://www.google.com/recaptcha/api.js?render=<?= rawurlencode($tk_recaptcha_sitekey) ?>"></script>
    <?php } ?>
<?php } ?>
<?php if (!empty($setting['analytics'])) { ?><?= htmlspecialchars_decode($setting['analytics']) ?><?php } ?>
<?php if (!empty($setting['footjs'])) { ?><?= htmlspecialchars_decode($setting['footjs']) ?><?php } ?>

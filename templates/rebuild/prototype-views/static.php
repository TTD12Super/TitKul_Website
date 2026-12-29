<section data-view="static" class="bg-white">
      <!-- Editorial White Hero -->
      <div class="relative overflow-hidden bg-white tk-grid-light border-b border-tk-line py-20 lg:py-24">
        <div class="absolute -left-24 bottom-0 w-80 h-80 rounded-full bg-tk-blue/6 blur-[90px] tk-orb-drift pointer-events-none"></div>
        <div class="relative z-10 max-w-7xl mx-auto px-6 grid lg:grid-cols-12 gap-12 items-center">
          <div class="lg:col-span-6 space-y-5">
            <span class="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-tk-blue-soft text-tk-blue text-[11px] font-bold uppercase tracking-[0.16em]">Công Ty Cổ Phần TITKUL</span>
            <h1 class="tk-hero-title text-4xl sm:text-5xl lg:text-[54px] font-extrabold text-tk-navy leading-[1.08] tracking-tight">
              Công nghệ giáo dục bắt đầu từ <span class="tk-text-shimmer">sự thấu hiểu</span>
            </h1>
            <p class="text-base sm:text-lg text-tk-muted leading-relaxed">
              <?= tk_site_e($tk_static_intro !== '' ? $tk_static_intro : 'Công ty Cổ Phần Titkul được thành lập năm 2020, chức năng kinh doanh chính là chuyên về nghiên cứu & sản xuất phần mềm ứng dụng trí tuệ nhân tạo, đáp ứng nhu cầu chuyển đổi số cho các cơ quan, ban ngành và đặc biệt phát triển phần mềm hệ thống quản lý trường học thông minh phục vụ ngành Giáo dục có kết nối vào cơ sở dữ liệu dùng chung của Sở GD & ĐT Tp.HCM.') ?>
            </p>
            <div class="flex flex-wrap gap-3 pt-2">
              <a href="#about-timeline" class="px-6 py-3 rounded-full bg-tk-blue text-white text-sm font-bold shadow-md hover:bg-tk-blue-dark transition">Hành trình phát triển ↓</a>
              <a href="van-ban-phap-ly" class="px-6 py-3 rounded-full border border-tk-line text-tk-navy text-sm font-bold hover:border-tk-red transition">Văn bản pháp lý</a>
            </div>
          </div>

          <div class="lg:col-span-6 relative">
            <div class="tk-beam-card shadow-[0_24px_60px_rgba(7,27,67,0.12)]">
              <div class="rounded-[18px] overflow-hidden bg-white p-2.5">
                <img src="<?= tk_site_e($tk_static_photo) ?>" alt="<?= tk_site_e($tk_static_title) ?>" class="w-full h-[340px] object-cover rounded-[12px]">
              </div>
            </div>
            <!-- Rotating SVG Brand Seal -->
            <div class="hidden sm:block absolute -top-6 -right-6 w-24 h-24 tk-float-delay pointer-events-none">
              <svg viewBox="0 0 120 120" class="w-full h-full tk-spin-slow">
                <defs><path id="aboutSeal" d="M60,60 m-44,0 a44,44 0 1,1 88,0 a44,44 0 1,1 -88,0"/></defs>
                <circle cx="60" cy="60" r="56" fill="#FFFFFF" stroke="#E6ECF4" stroke-width="2"/>
                <text fill="#071B43" font-size="9.5" font-weight="700" letter-spacing="2.8">
                  <textPath href="#aboutSeal">EST. 2020 • TITKUL • EDTECH •</textPath>
                </text>
              </svg>
              <div class="absolute inset-0 grid place-items-center text-tk-red font-extrabold text-lg">★</div>
            </div>
          </div>
        </div>
      </div>

      <!-- Quick Verified Company Facts Bar -->
      <div class="bg-tk-mist border-b border-tk-line py-10">
        <div class="max-w-7xl mx-auto px-6 grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
          <div class="bg-white p-6 rounded-2xl border border-tk-line">
            <span class="text-[10px] font-bold uppercase tracking-widest text-tk-blue">Năm thành lập</span>
            <p class="text-2xl font-extrabold text-tk-navy mt-1">2020</p>
            <p class="text-xs text-tk-muted mt-1">TP. Hồ Chí Minh, Việt Nam</p>
          </div>
          <div class="bg-white p-6 rounded-2xl border border-tk-line">
            <span class="text-[10px] font-bold uppercase tracking-widest text-tk-red">Lĩnh vực cốt lõi</span>
            <p class="text-lg font-extrabold text-tk-navy mt-1">Phần mềm ứng dụng AI</p>
            <p class="text-xs text-tk-muted mt-1">Cơ quan, ban ngành · Giáo dục · Doanh nghiệp</p>
          </div>
          <div class="bg-white p-6 rounded-2xl border border-tk-line">
            <span class="text-[10px] font-bold uppercase tracking-widest text-tk-blue">Trụ sở chính</span>
            <p class="text-sm font-extrabold text-tk-navy mt-1 leading-snug"><?= tk_site_e($tk_static_address) ?></p>
            <p class="text-xs text-tk-muted mt-1">TP. Hồ Chí Minh</p>
          </div>
          <div class="bg-white p-6 rounded-2xl border border-tk-line">
            <span class="text-[10px] font-bold uppercase tracking-widest text-tk-red">Liên hệ chính thức</span>
            <p class="text-sm font-extrabold text-tk-navy mt-1"><?= tk_site_e($tk_static_phone) ?></p>
            <p class="text-xs text-tk-muted mt-1"><?= tk_site_e($tk_static_email) ?></p>
          </div>
        </div>
      </div>

      <!-- Vision / Mission / Core Values (White-first + Conic Beam) -->
      <div class="max-w-7xl mx-auto px-6 py-24">
        <div class="tk-reveal text-center max-w-3xl mx-auto mb-16 space-y-3">
          <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Điều Định Hướng</p>
          <h2 class="tk-sec-title text-3xl sm:text-4xl lg:text-5xl font-extrabold text-tk-navy">Tầm nhìn, Sứ mệnh &amp; Giá trị cốt lõi</h2>
        </div>

        <div class="grid lg:grid-cols-3 gap-7">
          <article class="tk-reveal rounded-3xl bg-white border border-tk-line p-2.5 shadow-sm hover:shadow-xl transition flex flex-col">
            <img src="assets/images/titkul/practical/digital-transformation-event.png" alt="Tầm nhìn" class="h-48 w-full object-cover rounded-2xl mb-5">
            <div class="px-4 pb-5 flex-1">
              <span class="inline-block px-3 py-1 rounded-full bg-tk-blue-soft text-tk-blue text-[10px] font-bold uppercase tracking-widest mb-3">Tầm nhìn</span>
              <h3 class="text-2xl font-extrabold text-tk-navy mb-3">Phần mềm giá trị thực tiễn cao</h3>
              <p class="text-sm text-tk-muted leading-relaxed">Cung cấp sản phẩm chuyển đổi số mang tính thực tiễn cao, đồng hành bền vững cùng nhà trường và doanh nghiệp tại Việt Nam.</p>
            </div>
          </article>

          <article class="tk-reveal rounded-3xl bg-white border border-tk-line p-2.5 shadow-sm hover:shadow-xl transition flex flex-col">
            <img src="assets/images/titkul/practical/school-training.png" alt="Sứ mệnh" class="h-48 w-full object-cover rounded-2xl mb-5">
            <div class="px-4 pb-5 flex-1">
              <span class="inline-block px-3 py-1 rounded-full bg-tk-red-soft text-tk-red text-[10px] font-bold uppercase tracking-widest mb-3">Sứ mệnh</span>
              <h3 class="text-2xl font-extrabold text-tk-navy mb-3">Phục vụ chuyển đổi số giáo dục</h3>
              <p class="text-sm text-tk-muted leading-relaxed">Không ngừng đổi mới và sáng tạo để giảm bớt thao tác thủ công, giúp giáo viên và nhà trường tập trung vào giá trị giáo dục cốt lõi.</p>
            </div>
          </article>

          <article class="tk-reveal tk-beam-card shadow-lg">
            <div class="rounded-[18px] bg-white p-2.5 h-full flex flex-col">
              <img src="assets/images/titkul/practical/titkul-display-team.png" alt="Giá trị cốt lõi" class="h-48 w-full object-cover rounded-2xl mb-5">
              <div class="px-4 pb-5 flex-1">
                <span class="inline-block px-3 py-1 rounded-full bg-tk-navy text-white text-[10px] font-bold uppercase tracking-widest mb-3">Giá trị cốt lõi</span>
                <h3 class="text-2xl font-extrabold text-tk-navy mb-3">Năng động · Chuyên nghiệp · Thực tiễn</h3>
                <div class="flex flex-wrap gap-2 mt-4">
                  <span class="px-3 py-1 rounded-full bg-tk-mist border border-tk-line text-xs font-bold text-tk-navy">Sáng tạo</span>
                  <span class="px-3 py-1 rounded-full bg-tk-mist border border-tk-line text-xs font-bold text-tk-navy">Đổi mới</span>
                  <span class="px-3 py-1 rounded-full bg-tk-mist border border-tk-line text-xs font-bold text-tk-navy">Thực tiễn</span>
                </div>
              </div>
            </div>
          </article>
        </div>
      </div>

      <!-- Journey Timeline -->
      <div id="about-timeline" class="bg-tk-mist border-y border-tk-line py-24">
        <div class="max-w-5xl mx-auto px-6">
          <!-- Editorial Essay Block -->
          <div class="tk-reveal mb-20 p-8 sm:p-11 rounded-3xl bg-white border border-tk-line grid md:grid-cols-12 gap-8 items-start">
            <div class="md:col-span-4 space-y-2">
              <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Triết Lý Phát Triển</p>
              <h2 class="text-2xl sm:text-3xl font-extrabold text-tk-navy leading-snug">Xây dựng từ thực tế lớp học, không từ lý thuyết xa rời</h2>
            </div>
            <div class="md:col-span-8 space-y-4 text-sm sm:text-base text-tk-muted leading-relaxed">
              <p>Chuyển đổi số trong giáo dục không chỉ là đưa một phần mềm mới vào trường học, mà là làm sao để Ban Giám Hiệu nắm thông tin gọn gàng hơn, giáo viên bớt áp lực tổng hợp cuối ngày, bộ phận bếp dễ quản lý thực đơn và phụ huynh yên tâm theo sát hành trình của con.</p>
              <p>Xuất phát từ tinh thần đó, TITKUL phát triển hệ sinh thái theo hướng linh hoạt: giao diện tiếng Việt rõ ràng, luồng thao tác sát nghiệp vụ thực tế và luôn sẵn sàng lắng nghe phản hồi trực tiếp từ các buổi tập huấn, hội thảo và chuyến khảo sát tại trường.</p>
            </div>
          </div>

          <div class="tk-reveal text-center max-w-2xl mx-auto mb-14">
            <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Hành Trình</p>
            <h2 class="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Chặng đường phát triển từ 2020</h2>
          </div>

          <div class="space-y-6 relative before:content-[''] before:hidden sm:before:block before:absolute before:left-[23px] before:top-4 before:bottom-4 before:w-[2px] before:bg-tk-line">
            <div class="tk-reveal flex flex-col sm:flex-row gap-5 items-start">
              <div class="w-12 h-12 shrink-0 rounded-full bg-white border-2 border-tk-blue text-tk-blue font-extrabold text-xs grid place-items-center z-10 shadow-sm">2020</div>
              <div class="flex-1 bg-white p-6 rounded-2xl border border-tk-line space-y-2">
                <h3 class="text-lg font-extrabold text-tk-navy">Khởi đầu tại TP. Hồ Chí Minh</h3>
                <p class="text-sm text-tk-muted leading-relaxed">Thành lập Công ty Cổ phần TITKUL với định hướng phát triển phần mềm phục vụ chuyển đổi số cho trường học và doanh nghiệp. Ngay từ những ngày đầu, đội ngũ đặt trọng tâm vào việc tìm hiểu kỹ quy trình quản lý thực tế của từng nhóm người dùng.</p>
              </div>
            </div>
            <div class="tk-reveal flex flex-col sm:flex-row gap-5 items-start">
              <div class="w-12 h-12 shrink-0 rounded-full bg-white border-2 border-tk-red text-tk-red font-extrabold text-xs grid place-items-center z-10 shadow-sm">→</div>
              <div class="flex-1 bg-white p-6 rounded-2xl border border-tk-line space-y-2">
                <h3 class="text-lg font-extrabold text-tk-navy">Mở rộng hệ sinh thái Web, Mobile App &amp; MiniApp</h3>
                <p class="text-sm text-tk-muted leading-relaxed">Phát triển song song cổng quản trị nhà trường trên máy tính, ứng dụng phụ huynh – giáo viên tách riêng theo đặc thù cấp học (HDSchool, H2School) và tiện ích Zalo MiniApp giúp phụ huynh tiếp cận ngay không cần cài đặt thêm ứng dụng mới.</p>
              </div>
            </div>
            <div class="tk-reveal flex flex-col sm:flex-row gap-5 items-start">
              <div class="w-12 h-12 shrink-0 rounded-full bg-white border-2 border-tk-navy text-tk-navy font-extrabold text-xs grid place-items-center z-10 shadow-sm">Nay</div>
              <div class="flex-1 bg-white p-6 rounded-2xl border border-tk-line space-y-2">
                <h3 class="text-lg font-extrabold text-tk-navy">Đồng hành thực tế &amp; kết nối cộng đồng</h3>
                <p class="text-sm text-tk-muted leading-relaxed">Liên tục tổ chức tập huấn trực tiếp tại trường, tham gia các ngày hội chuyển đổi số và triển lãm công nghệ, từng bước mở rộng ứng dụng AI và AIoT gắn liền với bài toán thực tiễn của môi trường giáo dục Việt Nam.</p>
              </div>
            </div>
          </div>
        </div>
      </div>

      <!-- 4 Pillars of Capability -->
      <div class="max-w-7xl mx-auto px-6 py-24">
        <div class="tk-reveal text-center max-w-3xl mx-auto mb-14">
          <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Năng Lực Cốt Lõi</p>
          <h2 class="tk-sec-title text-3xl sm:text-4xl font-extrabold text-tk-navy">Bốn lĩnh vực TITKUL tập trung đầu tư</h2>
        </div>

        <div class="grid sm:grid-cols-2 lg:grid-cols-4 gap-6">
          <div class="tk-reveal group p-7 rounded-2xl bg-white border border-tk-line hover:border-tk-blue transition hover:-translate-y-1">
            <div class="w-12 h-12 rounded-xl bg-tk-blue-soft text-tk-blue grid place-items-center text-xl mb-5 group-hover:rotate-[360deg] transition-transform duration-700">⌘</div>
            <h3 class="text-lg font-extrabold text-tk-navy mb-2">Phần mềm giáo dục</h3>
            <p class="text-sm text-tk-muted leading-relaxed">Thiết kế nền tảng quản lý số bằng Website và App, kết nối hoạt động của nhà trường và giúp giáo viên, phụ huynh, học sinh thuận tiện trao đổi thông tin từ mầm non đến THPT.</p>
          </div>
          <div class="tk-reveal group p-7 rounded-2xl bg-white border border-tk-line hover:border-tk-red transition hover:-translate-y-1">
            <div class="w-12 h-12 rounded-xl bg-tk-red-soft text-tk-red grid place-items-center text-xl mb-5 group-hover:rotate-[360deg] transition-transform duration-700">✦</div>
            <h3 class="text-lg font-extrabold text-tk-navy mb-2">Ứng dụng AI</h3>
            <p class="text-sm text-tk-muted leading-relaxed">Nghiên cứu công cụ thông minh hỗ trợ điểm danh, theo dõi dinh dưỡng và cảnh báo kịp thời.</p>
          </div>
          <div class="tk-reveal group p-7 rounded-2xl bg-white border border-tk-line hover:border-tk-blue transition hover:-translate-y-1">
            <div class="w-12 h-12 rounded-xl bg-tk-blue-soft text-tk-blue grid place-items-center text-xl mb-5 group-hover:rotate-[360deg] transition-transform duration-700">◎</div>
            <h3 class="text-lg font-extrabold text-tk-navy mb-2">Thiết bị AIoT</h3>
            <p class="text-sm text-tk-muted leading-relaxed">Thẻ thông minh TITKUL tích hợp với xe buýt và căn tin trường học, hỗ trợ học sinh trong các hoạt động hằng ngày.</p>
          </div>
          <div class="tk-reveal group p-7 rounded-2xl bg-white border border-tk-line hover:border-tk-red transition hover:-translate-y-1">
            <div class="w-12 h-12 rounded-xl bg-tk-red-soft text-tk-red grid place-items-center text-xl mb-5 group-hover:rotate-[360deg] transition-transform duration-700">♡</div>
            <h3 class="text-lg font-extrabold text-tk-navy mb-2">Đồng hành vận hành</h3>
            <p class="text-sm text-tk-muted leading-relaxed">Khảo sát tận nơi, tập huấn trực tiếp và hỗ trợ xuyên suốt cùng nhà trường.</p>
          </div>
        </div>
      </div>

      <!-- Offline Culture Spread -->
      <div class="bg-tk-mist border-y border-tk-line py-20">
        <div class="max-w-7xl mx-auto px-6 grid lg:grid-cols-12 gap-8 items-center">
          <div class="lg:col-span-5 space-y-4">
            <p class="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Con Người &amp; Văn Hóa</p>
            <h2 class="text-3xl sm:text-4xl font-extrabold text-tk-navy leading-tight">Làm công nghệ nhưng luôn giữ sự gần gũi</h2>
            <p class="text-sm text-tk-muted leading-relaxed">Chúng tôi tin rằng giải pháp phù hợp bắt đầu từ việc lắng nghe những câu chuyện và nhịp vận hành thực tế tại từng trường. TITKUL cùng nhà trường trao đổi với Ban Giám Hiệu, giáo viên và bộ phận bán trú để hiểu rõ nhu cầu. Từ đó, chúng tôi đồng hành trong quá trình lựa chọn, triển khai và cải tiến công cụ số phù hợp với cộng đồng nhà trường.</p>
            <a href="#casestudy" data-view-link="casestudy" class="inline-flex items-center gap-2 text-sm font-bold text-tk-blue hover:text-tk-red transition">Xem hình ảnh thực tế →</a>
          </div>
          <div class="lg:col-span-7 grid sm:grid-cols-2 gap-4">
            <img data-lightbox="assets/images/titkul/practical/school-solution-demo.png" data-caption="Trình diễn giải pháp trực tiếp cùng thầy cô" src="assets/images/titkul/practical/school-solution-demo.png" alt="Demo tại trường" class="cursor-zoom-in h-64 w-full object-cover rounded-2xl border border-tk-line shadow-sm hover:shadow-lg transition">
            <img data-lightbox="assets/images/titkul/dangky-side.webp" data-caption="Gian hàng triển lãm Công ty Cổ phần TITKUL" src="assets/images/titkul/dangky-side.webp" alt="Gian hàng TITKUL" class="cursor-zoom-in h-64 w-full object-cover rounded-2xl border border-tk-line shadow-sm hover:shadow-lg transition">
          </div>
        </div>
      </div>

    </section>

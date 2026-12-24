<section data-view="contact" class="bg-white">
      <div class="bg-white tk-grid-light border-b border-tk-line py-16">
        <div class="max-w-7xl mx-auto px-6">
          <p class="text-xs font-bold uppercase tracking-[0.16em] text-tk-blue mb-2">Liên Hệ TITKUL</p>
          <h1 class="tk-hero-title text-4xl sm:text-5xl font-extrabold text-tk-navy">Mọi kết nối tốt bắt đầu từ <span class="tk-text-shimmer">một cuộc trò chuyện.</span></h1>
        </div>
      </div>
      <div class="max-w-7xl mx-auto px-6 py-16 grid lg:grid-cols-12 gap-10 items-start">
        <aside class="lg:col-span-5 p-8 rounded-3xl bg-tk-mist border border-tk-line space-y-5">
          <h2 class="text-2xl font-extrabold text-tk-navy">Công ty Cổ phần TITKUL</h2>
          <p class="text-sm text-tk-muted leading-relaxed">Đội ngũ tư vấn và triển khai của TITKUL luôn sẵn sàng lắng nghe nhu cầu riêng của từng trường học, tổ chức và doanh nghiệp để đề xuất hướng tiếp cận phù hợp nhất.</p>
          <div class="border-t border-tk-line pt-4"><span class="text-[10px] font-bold uppercase tracking-widest text-tk-muted">Địa chỉ</span><p class="text-sm font-semibold text-tk-navy mt-1">572/14B Âu Cơ, Phường Bảy Hiền, TP. Hồ Chí Minh</p></div>
          <div class="border-t border-tk-line pt-4"><span class="text-[10px] font-bold uppercase tracking-widest text-tk-muted">Điện thoại / Hotline</span><p class="text-sm font-semibold text-tk-navy mt-1">(028) 7778.7972 · 094.242.9989</p></div>
          <div class="border-t border-tk-line pt-4"><span class="text-[10px] font-bold uppercase tracking-widest text-tk-muted">Email</span><p class="text-sm font-semibold text-tk-blue mt-1">support@titkul.com</p></div>
          <div class="border-t border-tk-line pt-4 space-y-2">
            <span class="text-[10px] font-bold uppercase tracking-widest text-tk-red">Khi liên hệ cùng TITKUL</span>
            <ul class="space-y-1.5 text-xs text-tk-navy font-medium">
              <li>✓ Trao đổi đúng bài toán thực tế của đơn vị</li>
              <li>✓ Sắp xếp demo trực tiếp Web / App / MiniApp</li>
              <li>✓ Tư vấn lộ trình tập huấn &amp; đồng hành phù hợp</li>
            </ul>
          </div>
        </aside>

        <div class="lg:col-span-7 p-8 sm:p-10 rounded-3xl bg-white border border-tk-line shadow-[0_14px_40px_rgba(7,27,67,0.06)]">
          <form id="contactForm" method="post" action="" class="space-y-4">
            <div class="grid sm:grid-cols-2 gap-4">
              <label class="block text-xs font-bold text-tk-navy">Họ và tên <span class="text-tk-red">*</span>
                <input type="text" name="ten" required placeholder="Nhập họ và tên" class="mt-1.5 w-full px-4 py-3 rounded-xl border border-tk-line bg-tk-mist/60 text-sm font-normal focus:outline-none focus:border-tk-blue focus:ring-4 focus:ring-tk-blue/10 focus:bg-white">
              </label>
              <label class="block text-xs font-bold text-tk-navy">Số điện thoại <span class="text-tk-red">*</span>
                <input type="tel" name="dienthoai" required placeholder="Nhập số điện thoại" class="mt-1.5 w-full px-4 py-3 rounded-xl border border-tk-line bg-tk-mist/60 text-sm font-normal focus:outline-none focus:border-tk-blue focus:ring-4 focus:ring-tk-blue/10 focus:bg-white">
              </label>
            </div>
            <label class="block text-xs font-bold text-tk-navy">Email
              <input type="email" name="email" placeholder="name@school.edu.vn" class="mt-1.5 w-full px-4 py-3 rounded-xl border border-tk-line bg-tk-mist/60 text-sm font-normal focus:outline-none focus:border-tk-blue focus:ring-4 focus:ring-tk-blue/10 focus:bg-white">
            </label>
            <fieldset>
              <legend class="text-xs font-bold text-tk-navy mb-2">Lĩnh vực hoạt động (<code>linhvuc[]</code>)</legend>
              <div class="flex flex-wrap gap-2">
                <label class="cursor-pointer"><input type="checkbox" name="linhvuc[]" value="Trường học" class="peer sr-only"><span class="inline-block px-4 py-2 rounded-full border border-tk-line text-xs font-bold text-tk-muted peer-checked:bg-tk-blue peer-checked:text-white peer-checked:border-tk-blue transition">Trường học</span></label>
                <label class="cursor-pointer"><input type="checkbox" name="linhvuc[]" value="Công ty/Doanh nghiệp" class="peer sr-only"><span class="inline-block px-4 py-2 rounded-full border border-tk-line text-xs font-bold text-tk-muted peer-checked:bg-tk-blue peer-checked:text-white peer-checked:border-tk-blue transition">Doanh nghiệp</span></label>
                <label class="cursor-pointer"><input type="checkbox" name="linhvuc[]" value="Khu Công nghiệp" class="peer sr-only"><span class="inline-block px-4 py-2 rounded-full border border-tk-line text-xs font-bold text-tk-muted peer-checked:bg-tk-blue peer-checked:text-white peer-checked:border-tk-blue transition">Khu công nghiệp</span></label>
                <label class="cursor-pointer"><input type="checkbox" name="linhvuc[]" value="Khác" class="peer sr-only"><span class="inline-block px-4 py-2 rounded-full border border-tk-line text-xs font-bold text-tk-muted peer-checked:bg-tk-blue peer-checked:text-white peer-checked:border-tk-blue transition">Khác</span></label>
              </div>
            </fieldset>
            <label class="block text-xs font-bold text-tk-navy">Nội dung
              <textarea name="noidung" rows="4" placeholder="Chia sẻ ngắn gọn nhu cầu của bạn" class="mt-1.5 w-full px-4 py-3 rounded-xl border border-tk-line bg-tk-mist/60 text-sm font-normal focus:outline-none focus:border-tk-blue focus:ring-4 focus:ring-tk-blue/10 focus:bg-white"></textarea>
            </label>
            <input type="hidden" name="diachi" value="">
            <input type="hidden" name="tieude" value="Liên hệ từ website">
            <input type="hidden" name="recaptcha_response_contact" value="">
            <div id="contactFeedback" class="hidden p-3.5 rounded-xl text-xs font-bold"></div>
            <button type="submit" name="submit-contact" class="px-8 py-3.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark text-white font-bold text-sm shadow-md transition cursor-pointer">Gửi yêu cầu ↗</button>
          </form>
        </div>
      </div>
    </section>

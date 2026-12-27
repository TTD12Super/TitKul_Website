"use client";

import { useState, type FormEvent } from "react";
import { RebuildHeader } from "./RebuildHeader";
import { SiteFooter } from "./SiteFooter";
import { submitPublicContact, type PublicContactRequest } from "@/lib/publicApi";
import { isInvalidOptionalEmail } from "@/lib/formValidation";

type ContactState = { kind: "idle" | "sending" | "success" | "error"; message: string };

export function ContactPage() {
  const [state, setState] = useState<ContactState>({ kind: "idle", message: "" });
  const [validationHints, setValidationHints] = useState({ ten: false, dienthoai: false, email: false });

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const formData = new FormData(form);
    const payload: PublicContactRequest = {
      ten: String(formData.get("ten") ?? ""),
      dienthoai: String(formData.get("dienthoai") ?? ""),
      email: String(formData.get("email") ?? ""),
      diachi: String(formData.get("diachi") ?? ""),
      tieude: String(formData.get("tieude") ?? "Liên hệ từ website"),
      noidung: String(formData.get("noidung") ?? ""),
      linhvuc: formData.getAll("linhvuc[]").map(String),
      captcha_token: "",
    };
    setState({ kind: "sending", message: "Đang gửi yêu cầu…" });
    try {
      await submitPublicContact(payload);
      form.reset();
      setState({ kind: "success", message: "TITKUL đã nhận yêu cầu. Đội ngũ sẽ liên hệ lại với bạn." });
    } catch (error) {
      setState({ kind: "error", message: error instanceof Error ? error.message : "Không thể gửi yêu cầu lúc này. Vui lòng thử lại sau." });
    }
  }

  return (
    <>
      <RebuildHeader />
      <main data-view="contact" className="bg-white overflow-x-clip">
        <section className="bg-white tk-grid-light border-b border-tk-line py-14 sm:py-20">
          <div className="max-w-7xl mx-auto px-6">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Liên hệ TITKUL</p>
            <h1 className="tk-hero-title mt-3 max-w-5xl text-4xl sm:text-5xl font-extrabold leading-tight text-tk-navy">Mọi kết nối tốt bắt đầu từ<br /><span className="tk-text-shimmer">một cuộc trò chuyện.</span></h1>
            <p className="mt-5 max-w-2xl text-base sm:text-lg leading-relaxed text-tk-muted">Chia sẻ mục tiêu của bạn. Đội ngũ TITKUL sẽ liên hệ để cùng tìm hướng đi phù hợp.</p>
          </div>
        </section>
        <section className="max-w-7xl mx-auto px-6 py-12 sm:py-16 grid lg:grid-cols-12 gap-8 items-start">
          <aside className="lg:col-span-5 rounded-3xl border border-tk-line bg-tk-mist p-7 sm:p-9">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-red">Thông tin liên hệ</p><h2 className="mt-3 text-2xl sm:text-3xl font-extrabold text-tk-navy">TITKUL - Đăng Ký Tư Vấn</h2>
            <p className="mt-3 text-sm leading-relaxed text-tk-muted">Đội ngũ tư vấn và triển khai của TITKUL sẵn sàng lắng nghe nhu cầu riêng của từng trường học, tổ chức và doanh nghiệp.</p>
            <div className="mt-7 space-y-5">
              <div className="border-t border-tk-line pt-4"><span className="text-[10px] font-bold uppercase tracking-widest text-tk-muted">Địa chỉ</span><p className="mt-1 text-sm font-semibold text-tk-navy">572/14B Âu Cơ, Phường Bảy Hiền, Tp.HCM</p></div>
              <div className="border-t border-tk-line pt-4"><span className="text-[10px] font-bold uppercase tracking-widest text-tk-muted">Điện thoại / Hotline</span><p className="mt-1 text-sm font-semibold text-tk-navy"><a href="tel:02877787972">(028) 7778.7972</a> · <a href="tel:0942429989">094.242.9989</a></p></div>
              <div className="border-t border-tk-line pt-4"><span className="text-[10px] font-bold uppercase tracking-widest text-tk-muted">Email</span><p className="mt-1 text-sm font-semibold text-tk-blue"><a href="mailto:kinhdoanh@titkul.com">kinhdoanh@titkul.com</a></p></div>
            </div>
            <div className="mt-7 rounded-2xl border border-tk-line bg-white p-5"><p className="text-[10px] font-bold uppercase tracking-widest text-tk-red">Khi liên hệ cùng TITKUL</p><ul className="mt-3 space-y-2 text-sm font-medium text-tk-navy"><li>✓ Trao đổi theo bài toán thực tế của đơn vị</li><li>✓ Sắp xếp demo Web / App / MiniApp</li><li>✓ Tư vấn lộ trình tập huấn và đồng hành</li></ul></div>
          </aside>

          <div className="lg:col-span-7 rounded-3xl border border-tk-line bg-white p-6 sm:p-9 shadow-[0_14px_40px_rgba(7,27,67,0.06)]">
            <p className="text-[11px] font-bold uppercase tracking-[0.16em] text-tk-blue">Gửi lời nhắn</p><h2 className="mt-2 text-2xl sm:text-3xl font-extrabold text-tk-navy">Hãy cho chúng tôi biết<br className="hidden sm:block" /> bạn đang cần gì.</h2>
            <form id="contactForm" method="post" action="/api/public/contact" onSubmit={handleSubmit} className="mt-7 space-y-4" autoComplete="on">
              <div className="grid sm:grid-cols-2 gap-4">
                <label className="block text-xs font-bold text-tk-navy">Họ và tên <span className="text-tk-red">*</span><input type="text" name="ten" required minLength={2} maxLength={150} onChange={(event) => { const value = event.currentTarget.value; setValidationHints((current) => ({ ...current, ten: value.trim().length < 2 })); }} className="mt-1.5 w-full px-4 py-3 rounded-xl border border-tk-line bg-tk-mist/60 text-sm font-normal focus:outline-none focus:border-tk-blue focus:ring-4 focus:ring-tk-blue/10 focus:bg-white" />{validationHints.ten && <small className="block mt-1 text-[11px] font-normal text-tk-red">Vui lòng nhập họ và tên</small>}</label>
                <label className="block text-xs font-bold text-tk-navy">Số điện thoại <span className="text-tk-red">*</span><input type="tel" name="dienthoai" required minLength={7} maxLength={40} onChange={(event) => { const value = event.currentTarget.value; setValidationHints((current) => ({ ...current, dienthoai: value.trim().length < 7 })); }} className="mt-1.5 w-full px-4 py-3 rounded-xl border border-tk-line bg-tk-mist/60 text-sm font-normal focus:outline-none focus:border-tk-blue focus:ring-4 focus:ring-tk-blue/10 focus:bg-white" />{validationHints.dienthoai && <small className="block mt-1 text-[11px] font-normal text-tk-red">Vui lòng nhập số điện thoại</small>}</label>
              </div>
              <label className="block text-xs font-bold text-tk-navy">Email<input type="email" name="email" maxLength={254} onChange={(event) => { const { value } = event.currentTarget; const isValid = event.currentTarget.validity.valid; setValidationHints((current) => ({ ...current, email: isInvalidOptionalEmail(value, isValid) })); }} className="mt-1.5 w-full px-4 py-3 rounded-xl border border-tk-line bg-tk-mist/60 text-sm font-normal focus:outline-none focus:border-tk-blue focus:ring-4 focus:ring-tk-blue/10 focus:bg-white" />{validationHints.email && <small className="block mt-1 text-[11px] font-normal text-tk-red">Vui lòng nhập địa chỉ email</small>}</label>
                <fieldset><legend className="mb-2 text-xs font-bold text-tk-navy">Lĩnh vực hoạt động</legend><div className="flex flex-wrap gap-2">
                {[["Trường học", "Trường học"], ["Công ty/Doanh nghiệp", "Doanh nghiệp"], ["Khu Công nghiệp", "Khu công nghiệp"], ["Khác", "Khác"]].map(([value, label]) => <label key={value} className="cursor-pointer"><input type="checkbox" name="linhvuc[]" value={value} className="peer sr-only" /><span className="inline-block px-4 py-2 rounded-full border border-tk-line text-xs font-bold text-tk-muted peer-checked:bg-tk-blue peer-checked:text-white peer-checked:border-tk-blue transition">{label}</span></label>)}
              </div></fieldset>
              <label className="block text-xs font-bold text-tk-navy">Nội dung<textarea name="noidung" rows={5} maxLength={10000} placeholder="Chia sẻ ngắn gọn nhu cầu của bạn" className="mt-1.5 w-full rounded-xl border border-tk-line bg-tk-mist/60 px-4 py-3 text-sm font-normal focus:border-tk-blue focus:bg-white focus:outline-none focus:ring-4 focus:ring-tk-blue/10" /></label>
              <input type="hidden" name="diachi" value="" readOnly /><input type="hidden" name="tieude" value="Liên hệ từ website" readOnly />
              {state.message && <div id="contactFeedback" role={state.kind === "error" ? "alert" : "status"} aria-live="polite" className={`p-3.5 rounded-xl text-xs font-bold ${state.kind === "error" ? "bg-tk-red-soft text-tk-red" : state.kind === "success" ? "bg-tk-blue-soft text-tk-blue" : "bg-tk-mist text-tk-muted"}`}>{state.message}</div>}
              <button type="submit" name="submit-contact" disabled={state.kind === "sending"} className="px-8 py-3.5 rounded-full bg-tk-blue hover:bg-tk-blue-dark disabled:opacity-60 text-white font-bold text-sm shadow-md transition cursor-pointer">{state.kind === "sending" ? "Đang gửi…" : "Gửi yêu cầu ↗"}</button>
              <p className="text-xs text-tk-muted">Thông tin của bạn được sử dụng để phản hồi yêu cầu tư vấn.</p>
            </form>
          </div>
        </section>
      </main>
      <SiteFooter />
    </>
  );
}

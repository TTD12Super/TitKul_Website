"use client";

import React, { useState, type FormEvent } from "react";
import { submitPublicContact, type PublicContactRequest } from "@/lib/publicApi";
import { isInvalidOptionalEmail } from "@/lib/formValidation";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

type ContactStatus = {
  kind: "idle" | "sending" | "success" | "error";
  message: string;
};

const CONTACT_TOPICS = [
  ["Trường học", "Trường mầm non / Nhóm trẻ"],
  ["Công ty/Doanh nghiệp", "Hệ thống giáo dục / Doanh nghiệp"],
  ["Khác", "Tập huấn & Tư vấn chuyển đổi số"],
] as const;

export function PreschoolContactMailboxForm({ compact = false }: { compact?: boolean }) {
  const [status, setStatus] = useState<ContactStatus>({ kind: "idle", message: "" });
  const [hints, setHints] = useState({ ten: false, dienthoai: false, email: false });

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (status.kind === "sending") return; // Anti-duplicate submit guard (Section 10.9)

    const form = event.currentTarget;
    const fd = new FormData(form);
    const ten = String(fd.get("ten") ?? "").trim();
    const dienthoai = String(fd.get("dienthoai") ?? "").trim();
    const email = String(fd.get("email") ?? "").trim();

    if (ten.length < 2 || dienthoai.length < 7) {
      setHints({
        ten: ten.length < 2,
        dienthoai: dienthoai.length < 7,
        email: false,
      });
      setStatus({
        kind: "error",
        message: "Quý Thầy Cô / Phụ huynh vui lòng kiểm tra lại Họ tên và Số điện thoại liên hệ.",
      });
      return;
    }

    const payload: PublicContactRequest = {
      ten,
      dienthoai,
      email,
      diachi: String(fd.get("diachi") ?? "").trim(),
      tieude: String(fd.get("tieude") ?? "Liên hệ từ website TITKUL Mầm non"),
      noidung: String(fd.get("noidung") ?? "").trim(),
      linhvuc: fd.getAll("linhvuc[]").map(String),
      captcha_token: "",
    };

    setStatus({ kind: "sending", message: "Máy bay giấy đang mang thư tới đội ngũ TITKUL…" });
    try {
      await submitPublicContact(payload);
      form.reset();
      setHints({ ten: false, dienthoai: false, email: false });
      setStatus({
        kind: "success",
        message:
          "TITKUL đã tiếp nhận lời nhắn thành công! Đội ngũ tư vấn mầm non sẽ sớm liên hệ lại cùng Quý Nhà trường.",
      });
    } catch (error) {
      setStatus({
        kind: "error",
        message:
          error instanceof Error
            ? error.message
            : "Chưa gửi được lời nhắn lúc này. Quý Nhà trường vui lòng thử lại hoặc gọi 094.242.9989.",
      });
    }
  }

  return (
    <div className="grid gap-8 lg:grid-cols-12 items-center">
      {/* Left column: Voi Con Mailbox Card & Verified Contact Info */}
      <aside className="lg:col-span-5 space-y-5">
        <div className="pk-crystal-card p-6 sm:p-8">
          <div className="flex items-center gap-4">
            <AnimatedMascot id="elephant" size={102} label="Voi con đưa thư TITKUL" />
            <div>
              <span className="inline-flex items-center gap-1.5 rounded-full bg-[#ffe89e] px-3 py-1 text-xs font-extrabold text-[#5e371e]">
                📮 Hòm thư khu vườn TITKUL
              </span>
              <h3 className="pk-display mt-2 text-2xl sm:text-3xl font-extrabold text-[#183b56]">
                Gửi lời nhắn đến TITKUL
              </h3>
            </div>
          </div>

          <div className="mt-5 space-y-2.5 text-sm font-bold text-[#183b56]">
            <div className="rounded-2xl border-2 border-[#edd5a5] bg-[#fff8e5] px-4 py-3">
              <span className="block text-[11px] font-extrabold uppercase tracking-wider text-[#b85200]">
                Địa chỉ trụ sở
              </span>
              <span>572/14B Âu Cơ, Phường Bảy Hiền, Tp.HCM</span>
            </div>
            <div className="rounded-2xl border-2 border-[#bce3fb] bg-[#eef9ff] px-4 py-3 flex flex-wrap items-center justify-between gap-2">
              <div>
                <span className="block text-[11px] font-extrabold uppercase tracking-wider text-[#0b6cb8]">
                  Điện thoại &amp; Hotline
                </span>
                <a href="tel:02877787972" className="hover:underline">(028) 7778.7972</a>
                {" · "}
                <a href="tel:0942429989" className="text-[#b85200] font-extrabold hover:underline">
                  094.242.9989
                </a>
              </div>
            </div>
            <div className="rounded-2xl border-2 border-[#d4f2bd] bg-[#f3fde9] px-4 py-3">
              <span className="block text-[11px] font-extrabold uppercase tracking-wider text-[#1e7a3b]">
                Hộp thư điện tử
              </span>
              <a href="mailto:kinhdoanh@titkul.com" className="text-[#0b6cb8] hover:underline">
                kinhdoanh@titkul.com
              </a>
            </div>
          </div>

          {!compact && (
            <div className="mt-5 flex flex-wrap gap-2">
              <a
                href="/phieu-dang-ky"
                className="rounded-full border-2 border-[#59c6f8] bg-white px-3.5 py-1.5 text-xs font-extrabold text-[#0b6cb8] hover:bg-[#eef9ff]"
              >
                📋 Mở Phiếu đăng ký dịch vụ →
              </a>
              <a
                href="/dang-ky-tap-huan"
                className="rounded-full border-2 border-[#f2b728] bg-white px-3.5 py-1.5 text-xs font-extrabold text-[#8f4c00] hover:bg-[#fff8e0]"
              >
                🎓 Đăng ký lịch tập huấn →
              </a>
            </div>
          )}
        </div>
      </aside>

      {/* Right column: Air-Mail Postcard Letter Form */}
      <div className="lg:col-span-7">
        <div className="pk-postcard">
          <div className="pk-postcard__inner p-6 sm:p-8">
            <div className="flex flex-wrap items-center justify-between gap-3 border-b-2 border-dashed border-[#e8cfa3] pb-4">
              <div>
                <span className="text-xs font-extrabold uppercase tracking-wider text-[#b85200]">
                  ✉️ Thiệp đăng ký tư vấn &amp; trải nghiệm demo
                </span>
                <h3 className="pk-display text-2xl sm:text-3xl font-extrabold text-[#183b56]">
                  Chia sẻ nhu cầu của Nhà trường
                </h3>
              </div>
              {/* Decorative postage stamp */}
              <div
                aria-hidden="true"
                className="flex h-14 w-12 items-center justify-center rounded-xl border-2 border-dashed border-[#e07c34] bg-[#fff2cc] shadow-xs rotate-3"
              >
                <svg width="28" height="28" viewBox="0 0 28 28" fill="none">
                  <path d="M24 4L4 12L12 15.5L15.5 24L24 4Z" fill="#209CEE" stroke="#183B56" strokeWidth="2" strokeLinejoin="round" />
                </svg>
              </div>
            </div>

            <form
              id="contactForm"
              method="post"
              action="/api/public/contact"
              onSubmit={handleSubmit}
              className="mt-5 space-y-4"
              autoComplete="on"
            >
              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-sm font-extrabold text-[#183b56]">
                  Họ và tên người liên hệ <span className="text-[#d92d20]">*</span>
                  <input
                    type="text"
                    name="ten"
                    required
                    minLength={2}
                    maxLength={150}
                    placeholder="VD: Cô Nguyễn Thị Lan"
                    onChange={(e) => {
                      const val = e.currentTarget.value;
                      setHints((cur) => ({ ...cur, ten: val.trim().length < 2 }));
                    }}
                    className="pk-input mt-1.5"
                  />
                  {hints.ten && (
                    <small className="mt-1 block text-xs font-bold text-[#d92d20]">
                      Vui lòng nhập họ và tên (tối thiểu 2 ký tự)
                    </small>
                  )}
                </label>

                <label className="block text-sm font-extrabold text-[#183b56]">
                  Số điện thoại <span className="text-[#d92d20]">*</span>
                  <input
                    type="tel"
                    name="dienthoai"
                    required
                    minLength={7}
                    maxLength={40}
                    placeholder="VD: 0909 123 456"
                    onChange={(e) => {
                      const val = e.currentTarget.value;
                      setHints((cur) => ({ ...cur, dienthoai: val.trim().length < 7 }));
                    }}
                    className="pk-input mt-1.5"
                  />
                  {hints.dienthoai && (
                    <small className="mt-1 block text-xs font-bold text-[#d92d20]">
                      Vui lòng nhập số điện thoại hợp lệ
                    </small>
                  )}
                </label>
              </div>

              <div className="grid gap-4 sm:grid-cols-2">
                <label className="block text-sm font-extrabold text-[#183b56]">
                  Email nhà trường / cá nhân
                  <input
                    type="email"
                    name="email"
                    maxLength={254}
                    placeholder="VD: mamnon@truong.edu.vn"
                    onChange={(e) => {
                      const { value, validity } = e.currentTarget;
                      setHints((cur) => ({ ...cur, email: isInvalidOptionalEmail(value, validity.valid) }));
                    }}
                    className="pk-input mt-1.5"
                  />
                  {hints.email && (
                    <small className="mt-1 block text-xs font-bold text-[#d92d20]">
                      Địa chỉ email chưa đúng định dạng
                    </small>
                  )}
                </label>

                <label className="block text-sm font-extrabold text-[#183b56]">
                  Tên trường / Địa chỉ
                  <input
                    type="text"
                    name="diachi"
                    maxLength={250}
                    placeholder="VD: Trường Mầm non Hoa Hướng Dương"
                    className="pk-input mt-1.5"
                  />
                </label>
              </div>

              <fieldset>
                <legend className="mb-2 text-sm font-extrabold text-[#183b56]">
                  Nội dung quan tâm
                </legend>
                <div className="flex flex-wrap gap-2">
                  {CONTACT_TOPICS.map(([val, label]) => (
                    <label key={val} className="cursor-pointer">
                      <input
                        type="checkbox"
                        name="linhvuc[]"
                        value={val}
                        defaultChecked={val === "Trường học"}
                        className="peer sr-only"
                      />
                      <span className="inline-flex min-h-[40px] items-center rounded-full border-2 border-[#dfc99f] bg-white px-4 py-1.5 text-xs font-extrabold text-[#2e5370] transition peer-checked:border-[#209cee] peer-checked:bg-[#e3f6ff] peer-checked:text-[#0b6cb8]">
                        {label}
                      </span>
                    </label>
                  ))}
                </div>
              </fieldset>

              <label className="block text-sm font-extrabold text-[#183b56]">
                Lời nhắn gửi đội ngũ TITKUL
                <textarea
                  name="noidung"
                  rows={4}
                  maxLength={10000}
                  placeholder="Chia sẻ quy mô nhóm lớp hoặc nội dung nhà trường muốn xem demo (Website quản lý, Sổ bé ngoan, Thực đơn BMI, Zalo MiniApp...)"
                  className="pk-input mt-1.5 min-h-[112px]"
                />
              </label>

              <input type="hidden" name="tieude" value="Liên hệ từ website TITKUL Mầm non" readOnly />

              {status.message && (
                <div
                  id="contactFeedback"
                  role={status.kind === "error" ? "alert" : "status"}
                  aria-live="polite"
                  className={`flex items-center gap-3 rounded-2xl border-2 px-4 py-3 text-sm font-extrabold ${
                    status.kind === "error"
                      ? "border-[#ff8a8a] bg-[#fff0f0] text-[#b42318]"
                      : status.kind === "success"
                      ? "border-[#40b96c] bg-[#ebfdf2] text-[#146c34]"
                      : "border-[#59c6f8] bg-[#eef9ff] text-[#0b6cb8]"
                  }`}
                >
                  {status.kind === "success" && (
                    <span className="pk-anim-plane-sent inline-flex shrink-0" aria-hidden="true">
                      <svg width="26" height="26" viewBox="0 0 24 24" fill="none">
                        <path d="M21 4L3 11L10 14L13 21L21 4Z" fill="#209CEE" stroke="#183B56" strokeWidth="2" />
                      </svg>
                    </span>
                  )}
                  <span>{status.message}</span>
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                <PlayfulButton
                  type="submit"
                  name="submit-contact"
                  disabled={status.kind === "sending"}
                  variant="candy-mango"
                  size="lg"
                  icon="paper-plane"
                >
                  {status.kind === "sending" ? "Đang gửi thư…" : "Gửi thông tin cho TITKUL"}
                </PlayfulButton>
                <span className="text-xs font-bold text-[#4a6b84]">
                  🔒 Bảo mật thông tin phản hồi nhà trường
                </span>
              </div>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}

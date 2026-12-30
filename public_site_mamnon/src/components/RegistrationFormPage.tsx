"use client";

import React, { useState, type FormEvent } from "react";
import { submitPublicRegistration, submitPublicTraining } from "@/lib/publicApi";
import { PreschoolHeader } from "@/components/preschool/layout/PreschoolHeader";
import { PreschoolFooter } from "@/components/preschool/layout/PreschoolFooter";
import { SceneSection } from "@/components/preschool/scenery/SceneSection";
import { SceneTransition } from "@/components/preschool/scenery/SceneTransition";
import { AnimatedMascot } from "@/components/preschool/mascots/AnimatedMascot";
import { PlayfulButton } from "@/components/preschool/ui/PlayfulButton";

type RegistrationKind = "consultation" | "training";
type FormState = { kind: "idle" | "sending" | "error" | "success"; message: string };

const consultationServices = [
  "Hệ thống điểm danh bằng Camera AI",
  "Kiểm soát ra vào / an ninh cổng trường",
  "Quản lý học sinh, hồ sơ học tập & Sổ bé ngoan",
  "Quản lý nhân sự, cán bộ - giáo viên",
  "Cổng thông tin điện tử nhà trường",
  "Thông báo, liên lạc phụ huynh - nhà trường (Zalo MiniApp)",
];
const trainingServices = [...consultationServices, "Truy xuất nguồn gốc & Thực đơn bán trú"];
const consultationMethods = [
  "Gọi điện tư vấn",
  "Gặp trực tiếp / khảo sát tại đơn vị",
  "Demo trực tuyến",
  "Gửi báo giá qua email",
];

export function RegistrationFormPage({ kind }: { kind: RegistrationKind }) {
  const training = kind === "training";
  const prefix = training ? "pth" : "pdk";
  const [state, setState] = useState<FormState>({ kind: "idle", message: "" });
  const [otherService, setOtherService] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (state.kind === "sending") return;
    const form = event.currentTarget;
    if (!form.checkValidity()) {
      form.reportValidity();
      setState({ kind: "error", message: "Vui lòng kiểm tra các trường bắt buộc và số điện thoại." });
      return;
    }

    const formData = new FormData(form);
    const base = {
      website: String(formData.get("website") ?? ""),
      donvi: String(formData.get("donvi") ?? ""),
      daidien: String(formData.get("daidien") ?? ""),
      chucvu: String(formData.get("chucvu") ?? ""),
      diachi: String(formData.get("diachi") ?? ""),
      dienthoai: String(formData.get("dienthoai") ?? ""),
      soluong_hocsinh: String(formData.get("soluong_hocsinh") ?? ""),
      soluong_canbo: String(formData.get("soluong_canbo") ?? ""),
      dichvu: formData.getAll("dichvu").map(String),
      ghichu: String(formData.get("ghichu") ?? ""),
    };

    setState({ kind: "sending", message: "Đang gửi phiếu về hệ thống TITKUL…" });
    try {
      const result = training
        ? await submitPublicTraining({
            ...base,
            thoigian_taphuan: String(formData.get("thoigian_taphuan") ?? ""),
          })
        : await submitPublicRegistration({
            ...base,
            email: String(formData.get("email") ?? ""),
            soluong_camera: String(formData.get("soluong_camera") ?? ""),
            soluong_coso: String(formData.get("soluong_coso") ?? ""),
            dichvu_khac: String(formData.get("dichvu_khac") ?? ""),
            hinhthuc: formData.getAll("hinhthuc").map(String),
          });
      form.reset();
      setOtherService(false);
      setState({ kind: "success", message: result.message });
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch (error) {
      setState({
        kind: "error",
        message: error instanceof Error ? error.message : "Lỗi kết nối. Vui lòng thử lại.",
      });
    }
  }

  const services = training ? trainingServices : consultationServices;

  return (
    <div className="pk-world min-h-screen">
      <SceneSection bgKey="bg02_sky_about" className="pb-16">
        <PreschoolHeader />
        <main
          data-view={training ? "training-registration" : "registration"}
          data-form-kind={kind}
          className="mx-auto max-w-4xl px-4 sm:px-6 pt-8"
        >
          <div className="pk-postcard">
            <div className="pk-postcard__inner p-6 sm:p-10 space-y-6">
              <header className="flex flex-col sm:flex-row items-center gap-4 border-b-2 border-dashed border-[#e8cfa3] pb-6 text-center sm:text-left">
                <AnimatedMascot id={training ? "owl" : "elephant"} size={92} />
                <div>
                  <span className="inline-block rounded-full bg-[#ffe89e] px-3.5 py-1 text-xs font-extrabold text-[#7d491b]">
                    {training ? "🎓 Đào tạo trực tiếp tại nhà trường" : "🌟 Trải nghiệm miễn phí trong 1 học kỳ"}
                  </span>
                  <h1 className="pk-display mt-2 text-2xl sm:text-4xl font-extrabold text-[#183b56]">
                    {training ? "PHIẾU ĐĂNG KÝ TẬP HUẤN" : "PHIẾU ĐĂNG KÝ DỊCH VỤ MẦM NON"}
                  </h1>
                  <p className="mt-1 text-sm font-semibold text-[#2e5370]">
                    {training
                      ? "Quý Nhà trường chọn thời gian phù hợp để đội ngũ kỹ thuật TITKUL tới hướng dẫn trực tiếp cho các cô giáo."
                      : "Đăng ký tư vấn và trải nghiệm hệ sinh thái Website Quản Lý Trường Mầm Non & Zalo MiniApp."}
                  </p>
                </div>
              </header>

              {state.kind === "success" ? (
                <section className="rounded-3xl border-[3px] border-[#40b96c] bg-[#ebfdf2] p-8 text-center space-y-4" role="status" aria-live="polite">
                  <AnimatedMascot id="bear" size={96} />
                  <h2 className="pk-display text-2xl font-extrabold text-[#146c34]">
                    {training ? "Đã gửi phiếu đăng ký tập huấn thành công!" : "Đã gửi phiếu đăng ký thành công!"}
                  </h2>
                  <p className="text-sm font-bold text-[#183b56]">{state.message}</p>
                  <PlayfulButton href="/" variant="candy-green" icon="crayon-back">
                    Về trang chủ TITKUL Mầm non
                  </PlayfulButton>
                </section>
              ) : (
                <form id={`${prefix}Form`} onSubmit={handleSubmit} autoComplete="on" noValidate className="space-y-6">
                  <div className="hidden" aria-hidden="true">
                    <input type="text" name="website" tabIndex={-1} autoComplete="off" />
                  </div>

                  <section className="space-y-4">
                    <h2 className="pk-display text-xl font-extrabold text-[#183b56]">
                      1. Thông tin Trường mầm non / Đơn vị đăng ký
                    </h2>
                    <label className="block text-sm font-extrabold text-[#183b56]">
                      Tên trường / Đơn vị <span className="text-[#d92d20]">*</span>
                      <input
                        className="pk-input mt-1.5"
                        name="donvi"
                        maxLength={250}
                        required
                        placeholder="VD: Trường Mầm non Sao Mai"
                      />
                    </label>
                    <div className="grid gap-4 sm:grid-cols-2">
                      <label className="block text-sm font-extrabold text-[#183b56]">
                        Họ và tên người đại diện <span className="text-[#d92d20]">*</span>
                        <input
                          className="pk-input mt-1.5"
                          name="daidien"
                          maxLength={250}
                          required
                          placeholder="Nhập họ và tên"
                        />
                      </label>
                      <label className="block text-sm font-extrabold text-[#183b56]">
                        Chức vụ {training && <span className="text-[#d92d20]">*</span>}
                        <input
                          className="pk-input mt-1.5"
                          name="chucvu"
                          maxLength={250}
                          required={training}
                          placeholder="VD: Hiệu trưởng / Chủ trường"
                        />
                      </label>
                    </div>
                    <label className="block text-sm font-extrabold text-[#183b56]">
                      Địa chỉ trường
                      <input
                        className="pk-input mt-1.5"
                        name="diachi"
                        maxLength={500}
                        placeholder="Số nhà, đường, phường/xã, quận/tỉnh"
                      />
                    </label>
                    <div className="grid gap-4 sm:grid-cols-2">
                      <label className="block text-sm font-extrabold text-[#183b56]">
                        Số điện thoại <span className="text-[#d92d20]">*</span>
                        <input
                          className="pk-input mt-1.5"
                          name="dienthoai"
                          type="tel"
                          maxLength={20}
                          required
                          pattern="[0-9+().\s-]{8,20}"
                          placeholder="VD: 0909 123 456"
                        />
                      </label>
                      {!training && (
                        <label className="block text-sm font-extrabold text-[#183b56]">
                          Email
                          <input
                            className="pk-input mt-1.5"
                            name="email"
                            type="email"
                            maxLength={250}
                            placeholder="VD: mamnon@truong.edu.vn"
                          />
                        </label>
                      )}
                    </div>
                  </section>

                  <section className="space-y-4">
                    <h2 className="pk-display text-xl font-extrabold text-[#183b56]">
                      2. Quy mô nhà trường
                    </h2>
                    <div className="grid gap-4 sm:grid-cols-2">
                      <label className="block text-sm font-extrabold text-[#183b56]">
                        Số lượng bé theo học {training && <span className="text-[#d92d20]">*</span>}
                        <input
                          className="pk-input mt-1.5"
                          name="soluong_hocsinh"
                          type="number"
                          min="0"
                          required={training}
                          placeholder="VD: 250"
                        />
                      </label>
                      <label className="block text-sm font-extrabold text-[#183b56]">
                        Số lượng cán bộ, giáo viên {training && <span className="text-[#d92d20]">*</span>}
                        <input
                          className="pk-input mt-1.5"
                          name="soluong_canbo"
                          type="number"
                          min="0"
                          required={training}
                          placeholder="VD: 35"
                        />
                      </label>
                      {!training && (
                        <>
                          <label className="block text-sm font-extrabold text-[#183b56]">
                            Số cổng / khu vực điểm danh
                            <input
                              className="pk-input mt-1.5"
                              name="soluong_camera"
                              type="number"
                              min="0"
                              placeholder="VD: 2"
                            />
                          </label>
                          <label className="block text-sm font-extrabold text-[#183b56]">
                            Số cơ sở
                            <input
                              className="pk-input mt-1.5"
                              name="soluong_coso"
                              type="number"
                              min="0"
                              placeholder="VD: 1"
                            />
                          </label>
                        </>
                      )}
                    </div>
                  </section>

                  <section className="space-y-3">
                    <h2 className="pk-display text-xl font-extrabold text-[#183b56]">
                      3. Phân hệ giải pháp quan tâm
                    </h2>
                    <div className="grid gap-2.5 sm:grid-cols-2">
                      {services.map((service) => (
                        <label
                          key={service}
                          className="flex cursor-pointer items-center gap-2.5 rounded-2xl border-2 border-[#e5d2ad] bg-white px-3.5 py-2.5 text-sm font-bold text-[#183b56]"
                        >
                          <input type="checkbox" name="dichvu" value={service} className="h-4 w-4 accent-[#209cee]" />
                          <span>{service}</span>
                        </label>
                      ))}
                      {!training && (
                        <div className="sm:col-span-2 flex flex-wrap items-center gap-3 rounded-2xl border-2 border-[#e5d2ad] bg-white px-3.5 py-2.5">
                          <label className="flex items-center gap-2 text-sm font-bold text-[#183b56]">
                            <input
                              type="checkbox"
                              name="dichvu"
                              value="Khác"
                              checked={otherService}
                              onChange={() => setOtherService((v) => !v)}
                              className="h-4 w-4 accent-[#209cee]"
                            />
                            <span>Khác:</span>
                          </label>
                          <input
                            type="text"
                            name="dichvu_khac"
                            maxLength={250}
                            placeholder="Nhập nhu cầu khác của trường..."
                            onChange={(e) => {
                              if (e.currentTarget.value.trim()) setOtherService(true);
                            }}
                            className="pk-input flex-1 min-h-[40px] py-1.5"
                          />
                        </div>
                      )}
                    </div>
                  </section>

                  {!training ? (
                    <section className="space-y-3">
                      <h2 className="pk-display text-xl font-extrabold text-[#183b56]">
                        4. Hình thức tư vấn mong muốn
                      </h2>
                      <div className="grid gap-2.5 sm:grid-cols-2">
                        {consultationMethods.map((method) => (
                          <label
                            key={method}
                            className="flex cursor-pointer items-center gap-2.5 rounded-2xl border-2 border-[#e5d2ad] bg-white px-3.5 py-2.5 text-sm font-bold text-[#183b56]"
                          >
                            <input type="checkbox" name="hinhthuc" value={method} className="h-4 w-4 accent-[#209cee]" />
                            <span>{method}</span>
                          </label>
                        ))}
                      </div>
                    </section>
                  ) : (
                    <section className="space-y-2">
                      <h2 className="pk-display text-xl font-extrabold text-[#183b56]">
                        4. Thời gian tập huấn mong muốn <span className="text-[#d92d20]">*</span>
                      </h2>
                      <input className="pk-input max-w-xs" name="thoigian_taphuan" type="date" required />
                    </section>
                  )}

                  <section className="space-y-2">
                    <h2 className="pk-display text-xl font-extrabold text-[#183b56]">
                      5. Ghi chú thêm
                    </h2>
                    <textarea
                      className="pk-input min-h-[104px]"
                      name="ghichu"
                      rows={3}
                      maxLength={2000}
                      placeholder="Nội dung nhà trường muốn trao đổi thêm..."
                    />
                  </section>

                  {state.message && (
                    <div
                      role={state.kind === "error" ? "alert" : "status"}
                      aria-live="polite"
                      className={`rounded-2xl border-2 px-4 py-3 text-sm font-extrabold ${
                        state.kind === "error"
                          ? "border-[#ff8a8a] bg-[#fff0f0] text-[#b42318]"
                          : "border-[#59c6f8] bg-[#eef9ff] text-[#0b6cb8]"
                      }`}
                    >
                      {state.message}
                    </div>
                  )}

                  <PlayfulButton
                    type="submit"
                    disabled={state.kind === "sending"}
                    variant="candy-mango"
                    size="lg"
                    icon="paper-plane"
                  >
                    {state.kind === "sending"
                      ? "Đang gửi phiếu…"
                      : training
                      ? "Gửi Phiếu Đăng Ký Tập Huấn"
                      : "Gửi Phiếu Đăng Ký Dịch Vụ"}
                  </PlayfulButton>
                </form>
              )}
            </div>
          </div>
        </main>
      </SceneSection>

      <SceneTransition variant="forest-to-underground" />
      <PreschoolFooter />
    </div>
  );
}

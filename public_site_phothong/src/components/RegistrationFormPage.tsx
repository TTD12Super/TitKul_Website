"use client";

import { useState, type FormEvent } from "react";
import { submitPublicRegistration, submitPublicTraining } from "@/lib/publicApi";

type RegistrationKind = "consultation" | "training";
type FormState = { kind: "idle" | "sending" | "error" | "success"; message: string };

const consultationServices = [
  "Hệ thống điểm danh bằng Camera AI",
  "Kiểm soát ra vào / an ninh cổng trường",
  "Quản lý học sinh, hồ sơ học tập",
  "Quản lý nhân sự, cán bộ - giáo viên",
  "Cổng thông tin điện tử nhà trường",
  "Thông báo, liên lạc phụ huynh - nhà trường",
];
const trainingServices = [...consultationServices, "Truy xuất nguồn gốc"];
const consultationMethods = ["Gọi điện tư vấn", "Gặp trực tiếp / khảo sát tại đơn vị", "Demo trực tuyến", "Gửi báo giá qua email"];

function fieldClass(kind: RegistrationKind) {
  return kind === "training" ? "pth-input" : "pdk-input";
}

export function RegistrationFormPage({ kind }: { kind: RegistrationKind }) {
  const training = kind === "training";
  const prefix = training ? "pth" : "pdk";
  const [state, setState] = useState<FormState>({ kind: "idle", message: "" });
  const [otherService, setOtherService] = useState(false);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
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

    setState({ kind: "sending", message: "Đang gửi phiếu…" });
    try {
      const result = training
        ? await submitPublicTraining({ ...base, thoigian_taphuan: String(formData.get("thoigian_taphuan") ?? "") })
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
      setState({ kind: "error", message: error instanceof Error ? error.message : "Lỗi kết nối. Vui lòng thử lại." });
    }
  }

  function toggleOtherService() {
    setOtherService((value) => !value);
  }

  const services = training ? trainingServices : consultationServices;
  const title = training ? "PHIẾU ĐĂNG KÝ TẬP HUẤN" : "PHIẾU ĐĂNG KÝ";
  const subtitle = training ? "Hướng dẫn sử dụng phần mềm TITKUL" : "Sử dụng dịch vụ phần mềm TITKUL";
  const intro = training
    ? "TitKul tổ chức các buổi tập huấn, hướng dẫn sử dụng và cập nhật các tính năng mới cho Quý Thầy/Cô. Quý Thầy/Cô vui lòng điền đầy đủ thông tin và đăng ký thời gian tập huấn phù hợp. Đội ngũ TitKul sẽ chủ động liên hệ để xác nhận lịch và hỗ trợ nhà trường."
    : <>Đăng ký sử dụng dịch vụ sẽ được trải nghiệm <strong>miễn phí</strong> trong một học kỳ.</>;

  return <main className={`${prefix}-page`} data-view={training ? "training-registration" : "registration"} data-form-kind={kind}>
    <section className={`${prefix}-sheet`}>
      <header className={`${prefix}-head`}>
        <a className={`${prefix}-logo`} href="/" aria-label="TITKUL, về trang chủ"><b>Tit</b><span>Kul</span></a>
        <p className={`${prefix}-slogan`}>Giải pháp quản lý trường học thông minh</p>
        <h1 className={`${prefix}-title`}>{title}</h1>
        <p className={`${prefix}-subtitle`}>{subtitle}</p>
        <p className={`${prefix}-kinhgui`}><i>Bởi</i> <b>CÔNG TY CỔ PHẦN TITKUL</b></p>
        <p className={`${prefix}-intro`}>{intro}</p>
      </header>

      {state.kind === "success" ? <section className={`${prefix}-success`} role="status" aria-live="polite">
        <div className={`${prefix}-success-icon`} aria-hidden="true">✓</div>
        <h2>{training ? "Gửi phiếu đăng ký tập huấn thành công!" : "Gửi phiếu đăng ký thành công!"}</h2>
        <p>{state.message}</p>
        <p className={`${prefix}-success-home`}><a href="/">← Về trang chủ TITKUL</a></p>
      </section> : <form id={`${prefix}Form`} onSubmit={handleSubmit} autoComplete="on" noValidate>
        <div className={`${prefix}-hp`} aria-hidden="true"><label>Website<input type="text" name="website" tabIndex={-1} autoComplete="off" /></label></div>

        <section className={`${prefix}-sec`}>
          <h2 className={`${prefix}-sec-title`}><em>1.</em>Thông tin đơn vị / cá nhân đăng ký</h2>
          <label className={`${prefix}-field`} htmlFor={`${prefix}-donvi`}><span>Tên đơn vị / Trường học <b>*</b></span>
            <input className={fieldClass(kind)} id={`${prefix}-donvi`} name="donvi" maxLength={250} required placeholder="VD: Trường THCS Nguyễn Du" />
          </label>
          <div className={`${prefix}-grid2`}>
            <label className={`${prefix}-field`} htmlFor={`${prefix}-daidien`}><span>Họ và tên người đại diện <b>*</b></span>
              <input className={fieldClass(kind)} id={`${prefix}-daidien`} name="daidien" maxLength={250} autoComplete="name" required placeholder="Nhập họ và tên" />
            </label>
            <label className={`${prefix}-field`} htmlFor={`${prefix}-chucvu`}><span>Chức vụ{training && <> <b>*</b></>}</span>
              <input className={fieldClass(kind)} id={`${prefix}-chucvu`} name="chucvu" maxLength={250} autoComplete="organization-title" required={training} placeholder="VD: Hiệu trưởng" />
            </label>
          </div>
          <label className={`${prefix}-field`} htmlFor={`${prefix}-diachi`}><span>Địa chỉ</span>
            <input className={fieldClass(kind)} id={`${prefix}-diachi`} name="diachi" maxLength={500} autoComplete="street-address" placeholder="Số nhà, đường, phường/xã, tỉnh/thành phố" />
          </label>
          <div className={`${prefix}-grid2`}>
            <label className={`${prefix}-field`} htmlFor={`${prefix}-dienthoai`}><span>Số điện thoại <b>*</b></span>
              <input className={fieldClass(kind)} id={`${prefix}-dienthoai`} name="dienthoai" type="tel" maxLength={20} autoComplete="tel" required pattern="[0-9+().\s-]{8,20}" title="Nhập 8–20 ký tự gồm số, dấu +, dấu ngoặc, dấu chấm, gạch ngang hoặc khoảng trắng" placeholder="Nhập số điện thoại" />
            </label>
            {!training && <label className={`${prefix}-field`} htmlFor={`${prefix}-email`}><span>Email</span>
              <input className={fieldClass(kind)} id={`${prefix}-email`} name="email" type="email" maxLength={250} autoComplete="email" placeholder="Nhập địa chỉ email" />
            </label>}
          </div>
        </section>

        <section className={`${prefix}-sec`}>
          <h2 className={`${prefix}-sec-title`}><em>2.</em>Quy mô đơn vị</h2>
          <div className={`${prefix}-grid2`}>
            <label className={`${prefix}-field`} htmlFor={`${prefix}-hocsinh`}><span>Số lượng học sinh{training && <> <b>*</b></>}</span>
              <input className={fieldClass(kind)} id={`${prefix}-hocsinh`} name="soluong_hocsinh" type="number" min="0" required={training} placeholder="VD: 1200" />
            </label>
            <label className={`${prefix}-field`} htmlFor={`${prefix}-canbo`}><span>Số lượng cán bộ, giáo viên{training && <> <b>*</b></>}</span>
              <input className={fieldClass(kind)} id={`${prefix}-canbo`} name="soluong_canbo" type="number" min="0" required={training} placeholder="VD: 80" />
            </label>
            {!training && <>
              <label className={`${prefix}-field`} htmlFor={`${prefix}-camera`}><span>Số điểm/cổng cần lắp camera</span><input className={fieldClass(kind)} id={`${prefix}-camera`} name="soluong_camera" type="number" min="0" placeholder="VD: 4" /></label>
              <label className={`${prefix}-field`} htmlFor={`${prefix}-coso`}><span>Số cơ sở / chi nhánh</span><input className={fieldClass(kind)} id={`${prefix}-coso`} name="soluong_coso" type="number" min="0" placeholder="VD: 2" /></label>
            </>}
          </div>
        </section>

        <section className={`${prefix}-sec`}>
          <h2 className={`${prefix}-sec-title`}><em>3.</em>Dịch vụ quan tâm</h2>
          <p className={`${prefix}-hint`}>{training ? "Vui lòng đánh dấu (✓) vào các dịch vụ quý đơn vị đang sử dụng / quan tâm:" : "Vui lòng đánh dấu (✓) vào các dịch vụ quý đơn vị quan tâm:"}</p>
          <div className={`${prefix}-checks`}>
            {services.map((service) => <label className={`${prefix}-check`} key={service}><input type="checkbox" name="dichvu" value={service} /> <span>{service}</span></label>)}
            {!training && <label className={`${prefix}-check ${prefix}-check-khac`}><input type="checkbox" name="dichvu" value="Khác" checked={otherService} onChange={toggleOtherService} /> <span>Khác</span><input type="text" name="dichvu_khac" maxLength={250} placeholder="Nhập dịch vụ khác..." value={undefined} onClick={(event) => event.stopPropagation()} onChange={(event) => { if (event.currentTarget.value.trim()) setOtherService(true); }} /></label>}
          </div>
        </section>

        {!training && <section className="pdk-sec">
          <h2 className="pdk-sec-title"><em>4.</em>Hình thức tư vấn mong muốn</h2>
          <div className="pdk-checks">{consultationMethods.map((method) => <label className="pdk-check" key={method}><input type="checkbox" name="hinhthuc" value={method} /> <span>{method}</span></label>)}</div>
        </section>}

        {training && <section className="pth-sec">
          <h2 className="pth-sec-title"><em>4.</em>Thời gian tập huấn mong muốn</h2>
          <label className="pth-field" htmlFor="pth-thoigian"><span>Chọn thời gian tập huấn <b>*</b></span><input className="pth-input" id="pth-thoigian" name="thoigian_taphuan" type="date" required /></label>
        </section>}

        <section className={`${prefix}-sec`}>
          <h2 className={`${prefix}-sec-title`}><em>{training ? "5." : "5."}</em>Ghi chú thêm</h2>
          <label className={`${prefix}-field`} htmlFor={`${prefix}-ghichu`}><textarea className={`${prefix}-textarea`} id={`${prefix}-ghichu`} name="ghichu" rows={4} maxLength={2000} placeholder="Nội dung khác quý đơn vị muốn trao đổi thêm..." /></label>
        </section>

        <p className={`${prefix}-privacy`}>{training ? "Thông tin trên do quý đơn vị/cá nhân cung cấp sẽ được TITKUL bảo mật và chỉ sử dụng cho mục đích hỗ trợ, xác nhận lịch tập huấn." : "Thông tin trên do quý đơn vị/cá nhân cung cấp sẽ được TITKUL bảo mật và chỉ sử dụng cho mục đích tư vấn, liên hệ hỗ trợ dịch vụ."}</p>
        {state.message && <div className={`${prefix}-msg ${state.kind === "error" ? `${prefix}-msg--err` : ""}`} role={state.kind === "error" ? "alert" : "status"} aria-live="polite">{state.message}</div>}
        <button type="submit" className={`${prefix}-submit`} disabled={state.kind === "sending"}>{state.kind === "sending" ? "Đang gửi…" : training ? "Gửi Phiếu Đăng Ký Tập Huấn" : "Gửi Phiếu Đăng Ký"}</button>
      </form>}
    </section>
    <p className={`${prefix}-foot`}>Công Ty Cổ Phần TITKUL — Giải pháp quản lý trường học thông minh</p>
  </main>;
}

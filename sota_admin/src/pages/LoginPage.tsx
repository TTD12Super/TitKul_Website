import React, { useState } from "react";
import { apiFetch } from "../lib/api";
import { useApp } from "../context/AppContext";
import type { AdminUser } from "../lib/types";
import { Lock, User, Eye, EyeOff, ArrowRight, KeyRound, Mail, Loader2, ShieldCheck } from "lucide-react";

export function LoginPage() {
  const { loginSuccess, toast } = useApp();
  const [mode, setMode] = useState<"login" | "forgot" | "reset">("login");

  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [showPwd, setShowPwd] = useState(false);
  const [remember, setRemember] = useState(true);
  const [submitting, setSubmitting] = useState(false);

  const [resetEmail, setResetEmail] = useState("");
  const [resetToken, setResetToken] = useState("");
  const [newPassword, setNewPassword] = useState("");

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username.trim() || !password) {
      toast.error("Vui lòng nhập đầy đủ tên đăng nhập và mật khẩu");
      return;
    }
    setSubmitting(true);
    try {
      const res = await apiFetch<{
        access_token: string;
        user: AdminUser;
      }>("/api/auth/login", {
        method: "POST",
        json: { username: username.trim(), password, remember },
        skipAuthRedirect: true,
      });
      await loginSuccess(res.access_token, res.user, remember);
      toast.success(`Chào mừng trở lại, ${res.user.username}!`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Đăng nhập không thành công");
    } finally {
      setSubmitting(false);
    }
  };

  const handleForgot = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resetEmail.trim()) return;
    setSubmitting(true);
    try {
      await apiFetch("/api/auth/forgot-password", {
        method: "POST",
        json: { email: resetEmail.trim() },
        skipAuthRedirect: true,
      });
      toast.success("Nếu email khớp tài khoản quản trị, hướng dẫn đặt lại đã được gửi.");
      setMode("reset");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không gửi được yêu cầu");
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!resetToken.trim() || newPassword.length < 12) {
      toast.error("Mã token hợp lệ và mật khẩu tối thiểu 12 ký tự là bắt buộc");
      return;
    }
    setSubmitting(true);
    try {
      await apiFetch("/api/auth/reset-password", {
        method: "POST",
        json: { token: resetToken.trim(), new_password: newPassword },
        skipAuthRedirect: true,
      });
      toast.success("Đặt lại mật khẩu thành công! Hãy đăng nhập bằng mật khẩu mới.");
      setMode("login");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đặt lại được mật khẩu");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen flex flex-col lg:flex-row bg-gradient-to-br from-[#0072CE] via-[#0284C7] to-[#38BDF8]">
      {/* Left Brand Showcase */}
      <div className="lg:w-1/2 p-8 sm:p-12 lg:p-16 flex flex-col justify-between text-white relative overflow-hidden">
        <div className="absolute -top-24 -left-24 h-96 w-96 rounded-full bg-white/20 blur-3xl pointer-events-none" />
        <div className="absolute bottom-0 right-0 h-80 w-80 rounded-full bg-cyan-200/25 blur-3xl pointer-events-none" />

        <div className="relative z-10 inline-flex items-center gap-3 self-start rounded-2xl bg-white px-4 py-2.5 shadow-lg">
          <img
            src="./titkul-logo.png"
            alt="TITKUL"
            className="h-10 w-auto object-contain"
          />
        </div>

        <div className="relative z-10 my-10 lg:my-0 max-w-lg space-y-4">
          <div className="inline-flex items-center gap-2 rounded-full border border-white/30 bg-white/15 px-3.5 py-1 text-xs font-semibold text-white">
            <ShieldCheck className="w-4 h-4" />
            Hệ thống Quản trị Trung tâm
          </div>
          <h1 className="text-3xl sm:text-4xl font-extrabold leading-tight tracking-tight">
            Quản trị Website, Hộp thư, AI & Đăng bài Đa kênh.
          </h1>
        </div>

        <p className="relative z-10 text-xs text-sky-100">
          © {new Date().getFullYear()} Công ty Cổ phần TITKUL
        </p>
      </div>

      {/* Right Auth Card */}
      <div className="flex-1 flex items-center justify-center bg-[#F0F7FF] p-6 sm:p-12 lg:rounded-l-[2.5rem]">
        <div className="w-full max-w-md rounded-3xl border border-sky-100 bg-white p-8 sm:p-10 shadow-xl">
          {mode === "login" && (
            <>
              <div className="mb-6">
                <img
                  src="./titkul-logo.png"
                  alt="TITKUL"
                  className="h-9 w-auto object-contain mb-3 lg:hidden"
                />
                <h2 className="text-2xl font-extrabold text-slate-900">Đăng nhập Quản trị</h2>
              </div>

              <form onSubmit={(e) => void handleLogin(e)} className="space-y-5">
                <div>
                  <label className="block text-xs font-bold uppercase tracking-wider text-slate-600 mb-1.5">
                    Tên đăng nhập
                  </label>
                  <div className="relative">
                    <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      autoComplete="username"
                      value={username}
                      onChange={(e) => setUsername(e.target.value)}
                      placeholder="admin"
                      className="w-full rounded-xl border border-slate-300 pl-10 pr-4 py-2.5 text-sm text-slate-900 focus:border-[#1267CC] focus:ring-2 focus:ring-[#1267CC]/15 focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <div className="flex items-center justify-between mb-1.5">
                    <label className="block text-xs font-bold uppercase tracking-wider text-slate-600">
                      Mật khẩu
                    </label>
                    <button
                      type="button"
                      onClick={() => setMode("forgot")}
                      className="text-xs font-semibold text-[#1267CC] hover:underline"
                    >
                      Quên mật khẩu?
                    </button>
                  </div>
                  <div className="relative">
                    <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                    <input
                      type={showPwd ? "text" : "password"}
                      autoComplete="current-password"
                      value={password}
                      onChange={(e) => setPassword(e.target.value)}
                      placeholder="••••••••••••"
                      className="w-full rounded-xl border border-slate-300 pl-10 pr-10 py-2.5 text-sm text-slate-900 focus:border-[#1267CC] focus:ring-2 focus:ring-[#1267CC]/15 focus:outline-none"
                    />
                    <button
                      type="button"
                      onClick={() => setShowPwd((s) => !s)}
                      className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-700"
                    >
                      {showPwd ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                    </button>
                  </div>
                </div>

                <label className="flex items-center gap-2.5 cursor-pointer select-none">
                  <input
                    type="checkbox"
                    checked={remember}
                    onChange={(e) => setRemember(e.target.checked)}
                    className="h-4 w-4 rounded border-slate-300 text-[#1267CC] focus:ring-[#1267CC]"
                  />
                  <span className="text-sm text-slate-600">Duy trì phiên đăng nhập trên thiết bị này</span>
                </label>

                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-5 py-3 text-sm font-bold text-white shadow-md shadow-sky-500/25 hover:from-[#0369A1] hover:to-[#0284C7] transition disabled:opacity-50"
                >
                  {submitting ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <ArrowRight className="w-4 h-4" />
                  )}
                  {submitting ? "Đang xác thực..." : "Đăng nhập Hệ thống"}
                </button>
              </form>
            </>
          )}

          {mode === "forgot" && (
            <form onSubmit={(e) => void handleForgot(e)} className="space-y-5">
              <div>
                <h2 className="text-xl font-extrabold text-slate-900">Khôi phục mật khẩu</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Nhập địa chỉ email gắn với tài khoản Admin để nhận mã đặt lại mật khẩu.
                </p>
              </div>
              <div className="relative">
                <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                <input
                  type="email"
                  required
                  value={resetEmail}
                  onChange={(e) => setResetEmail(e.target.value)}
                  placeholder="admin@titkul.com"
                  className="w-full rounded-xl border border-slate-300 pl-10 pr-4 py-2.5 text-sm focus:border-[#1267CC] focus:outline-none"
                />
              </div>
              <div className="flex items-center justify-between gap-3">
                <button
                  type="button"
                  onClick={() => setMode("login")}
                  className="text-xs font-semibold text-slate-500 hover:text-slate-800"
                >
                  ← Quay lại đăng nhập
                </button>
                <button
                  type="button"
                  onClick={() => setMode("reset")}
                  className="text-xs font-semibold text-[#1267CC] hover:underline"
                >
                  Đã có mã Token?
                </button>
              </div>
              <button
                type="submit"
                disabled={submitting}
                className="w-full rounded-xl bg-[#1267CC] px-5 py-2.5 text-sm font-bold text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {submitting ? "Đang gửi..." : "Gửi yêu cầu khôi phục"}
              </button>
            </form>
          )}

          {mode === "reset" && (
            <form onSubmit={(e) => void handleReset(e)} className="space-y-4">
              <div>
                <h2 className="text-xl font-extrabold text-slate-900">Đặt mật khẩu mới</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Dán mã token khôi phục và nhập mật khẩu mới (tối thiểu 12 ký tự).
                </p>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">Mã Token</label>
                <div className="relative">
                  <KeyRound className="w-4 h-4 text-slate-400 absolute left-3.5 top-3" />
                  <textarea
                    rows={3}
                    value={resetToken}
                    onChange={(e) => setResetToken(e.target.value)}
                    className="w-full rounded-xl border border-slate-300 pl-10 pr-3 py-2 text-xs font-mono focus:border-[#1267CC] focus:outline-none"
                  />
                </div>
              </div>
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Mật khẩu mới (&ge; 12 ký tự)
                </label>
                <input
                  type="password"
                  minLength={12}
                  value={newPassword}
                  onChange={(e) => setNewPassword(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-[#1267CC] focus:outline-none"
                />
              </div>
              <div className="flex items-center justify-between pt-2">
                <button
                  type="button"
                  onClick={() => setMode("login")}
                  className="text-xs font-semibold text-slate-500 hover:text-slate-800"
                >
                  ← Quay lại đăng nhập
                </button>
                <button
                  type="submit"
                  disabled={submitting}
                  className="rounded-xl bg-[#1267CC] px-5 py-2.5 text-sm font-bold text-white hover:bg-blue-700 disabled:opacity-50"
                >
                  Lưu mật khẩu mới
                </button>
              </div>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}

import React, { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch, downloadAuthenticatedFile, formatUnixTime } from "../lib/api";
import type { DashboardSummary } from "../lib/types";
import { useApp } from "../context/AppContext";
import { AuthenticatedImage, Badge } from "../components/UiKit";
import {
  Activity,
  Users,
  Eye,
  MessageSquare,
  GraduationCap,
  ShoppingBag,
  QrCode,
  Download,
  ArrowUpRight,
  Share2,
  Package,
  Newspaper,
  HardDrive,
  RefreshCw,
  Calendar,
} from "lucide-react";

interface VisitDay {
  day: number;
  date: string;
  visits: number;
}

interface VisitStatsResponse {
  month: number;
  year: number;
  days_in_month: number;
  total: number;
  days: VisitDay[];
}

export function DashboardPage() {
  const { user, toast } = useApp();
  const now = new Date();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [stats, setStats] = useState<VisitStatsResponse | null>(null);
  const [month, setMonth] = useState<number>(now.getMonth() + 1);
  const [year, setYear] = useState<number>(now.getFullYear());
  const [loading, setLoading] = useState(true);
  const [loadingChart, setLoadingChart] = useState(false);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    try {
      const data = await apiFetch<DashboardSummary>("/api/admin/dashboard");
      setSummary(data);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được dữ liệu tổng quan");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  const loadChart = useCallback(
    async (m: number, y: number) => {
      setLoadingChart(true);
      try {
        const res = await apiFetch<VisitStatsResponse>(
          `/api/admin/statistics/visits?month=${m}&year=${y}`
        );
        setStats(res);
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Không tải được biểu đồ truy cập");
      } finally {
        setLoadingChart(false);
      }
    },
    [toast]
  );

  useEffect(() => {
    void loadSummary();
  }, [loadSummary]);

  useEffect(() => {
    void loadChart(month, year);
  }, [month, year, loadChart]);

  const maxVisits = Math.max(1, ...(stats?.days.map((d) => d.visits) || [1]));

  return (
    <div className="space-y-6">
      {/* Hero Banner */}
      <div className="relative overflow-hidden rounded-2xl bg-gradient-to-r from-[#0077E6] via-[#0EA5E9] to-[#38BDF8] p-5 sm:p-6 text-white shadow-md">
        <div className="relative z-10 flex flex-col md:flex-row md:items-center md:justify-between gap-4">
          <div className="flex items-center gap-4">
            <div className="hidden sm:flex items-center justify-center rounded-2xl bg-white px-3.5 py-2 shadow-sm shrink-0">
              <img
                src="./titkul-logo.png"
                alt="TITKUL"
                className="h-9 w-auto object-contain"
              />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-extrabold tracking-tight">
                Xin chào, {user?.ten || user?.username || "Quản trị viên"}
              </h1>
              <p className="text-xs sm:text-sm text-sky-50">
                Bảng điều khiển quản trị TITKUL
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <Link
              to="/social/multi"
              className="inline-flex items-center gap-2 rounded-xl bg-white px-4 py-2.5 text-xs sm:text-sm font-extrabold text-[#0284C7] shadow-sm hover:bg-sky-50 transition"
            >
              <Share2 className="w-4 h-4" />
              Đăng bài Mạng xã hội
            </Link>
            <button
              type="button"
              onClick={() => {
                void loadSummary();
                void loadChart(month, year);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white/15 border border-white/25 px-3.5 py-2.5 text-xs sm:text-sm font-semibold text-white hover:bg-white/25 transition"
            >
              <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} />
              Làm mới
            </button>
          </div>
        </div>
      </div>

      {/* KPI Grid */}
      <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
        <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Lượt truy cập
            </span>
            <div className="rounded-xl bg-blue-50 p-2.5 text-[#1267CC]">
              <Eye className="w-5 h-5" />
            </div>
          </div>
          <p className="mt-3 text-2xl font-extrabold text-slate-900">
            {(summary?.visits.total || 0).toLocaleString("vi-VN")}
          </p>
          <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-slate-500">
            <Badge tone="green">Online: {summary?.online || 0}</Badge>
            <span>Hôm nay: {summary?.visits.today || 0}</span>
            <span>• Tháng: {summary?.visits.month || 0}</span>
          </div>
        </div>

        <Link
          to="/inbox/newsletter/dang-ky-tu-van"
          className="group rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs hover:border-[#1267CC]/50 transition"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Đăng ký Tư vấn
            </span>
            <div className="rounded-xl bg-amber-50 p-2.5 text-amber-600">
              <MessageSquare className="w-5 h-5" />
            </div>
          </div>
          <p className="mt-3 text-2xl font-extrabold text-slate-900">
            {summary?.consultation.total || 0}
          </p>
          <div className="mt-2 flex items-center justify-between text-xs">
            <Badge tone={(summary?.consultation.unread || 0) > 0 ? "red" : "neutral"}>
              Chưa xử lý: {summary?.consultation.unread || 0}
            </Badge>
            <span className="inline-flex items-center gap-1 font-semibold text-[#1267CC] group-hover:underline">
              Xem hộp thư <ArrowUpRight className="w-3.5 h-3.5" />
            </span>
          </div>
        </Link>

        <Link
          to="/inbox/newsletter/dang-ky-tap-huan"
          className="group rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs hover:border-[#1267CC]/50 transition"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Đăng ký Tập huấn
            </span>
            <div className="rounded-xl bg-violet-50 p-2.5 text-violet-600">
              <GraduationCap className="w-5 h-5" />
            </div>
          </div>
          <p className="mt-3 text-2xl font-extrabold text-slate-900">
            {summary?.training.total || 0}
          </p>
          <div className="mt-2 flex items-center justify-between text-xs">
            <Badge tone={(summary?.training.unread || 0) > 0 ? "red" : "neutral"}>
              Chưa xử lý: {summary?.training.unread || 0}
            </Badge>
            <span className="inline-flex items-center gap-1 font-semibold text-[#1267CC] group-hover:underline">
              Xem danh sách <ArrowUpRight className="w-3.5 h-3.5" />
            </span>
          </div>
        </Link>

        <Link
          to="/orders"
          className="group rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs hover:border-[#1267CC]/50 transition"
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Đơn hàng & Liên hệ
            </span>
            <div className="rounded-xl bg-emerald-50 p-2.5 text-emerald-600">
              <ShoppingBag className="w-5 h-5" />
            </div>
          </div>
          <p className="mt-3 text-2xl font-extrabold text-slate-900">
            {summary?.orders.total || 0}{" "}
            <span className="text-sm font-medium text-slate-400">đơn</span>
          </p>
          <div className="mt-2 flex items-center justify-between text-xs">
            <Badge tone={(summary?.orders.pending || 0) > 0 ? "amber" : "neutral"}>
              Đơn mới: {summary?.orders.pending || 0}
            </Badge>
            <span className="text-slate-500">
              Liên hệ mới: <strong className="text-slate-800">{summary?.contact.unread || 0}</strong>
            </span>
          </div>
        </Link>
      </div>

      {/* Shortcuts Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <Link
          to="/content/product/san-pham"
          className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 hover:border-[#1267CC] hover:shadow-xs transition"
        >
          <div className="rounded-lg bg-blue-50 p-2 text-[#1267CC]">
            <Package className="w-4 h-4" />
          </div>
          <div>
            <p className="text-xs font-bold text-slate-900">Sản phẩm</p>
            <p className="text-[11px] text-slate-500">Quản lý & Xuất/Nhập Excel</p>
          </div>
        </Link>
        <Link
          to="/content/news/tin-tuc"
          className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 hover:border-[#1267CC] hover:shadow-xs transition"
        >
          <div className="rounded-lg bg-sky-50 p-2 text-sky-600">
            <Newspaper className="w-4 h-4" />
          </div>
          <div>
            <p className="text-xs font-bold text-slate-900">Tin tức & Bài viết</p>
            <p className="text-[11px] text-slate-500">Trợ lý AI viết bài chuẩn SEO</p>
          </div>
        </Link>
        <Link
          to="/social/config"
          className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 hover:border-[#1267CC] hover:shadow-xs transition"
        >
          <div className="rounded-lg bg-rose-50 p-2 text-[#ED3447]">
            <Users className="w-4 h-4" />
          </div>
          <div>
            <p className="text-xs font-bold text-slate-900">Cấu hình API & Kênh MXH</p>
            <p className="text-[11px] text-slate-500">Zalo OA, Zalo QR, FB, TikTok</p>
          </div>
        </Link>
        <Link
          to="/media"
          className="flex items-center gap-3 rounded-xl border border-slate-200 bg-white p-3.5 hover:border-[#1267CC] hover:shadow-xs transition"
        >
          <div className="rounded-lg bg-emerald-50 p-2 text-emerald-600">
            <HardDrive className="w-4 h-4" />
          </div>
          <div>
            <p className="text-xs font-bold text-slate-900">Kho Media & Watermark</p>
            <p className="text-[11px] text-slate-500">Quản lý tệp & đóng dấu ảnh</p>
          </div>
        </Link>
      </div>

      {/* Traffic Chart + QR Cards */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {/* Monthly Chart */}
        <div className="lg:col-span-2 rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-3 pb-4 border-b border-slate-100">
            <div>
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Calendar className="w-4 h-4 text-[#1267CC]" />
                Thống kê truy cập theo ngày
              </h2>
              <p className="text-xs text-slate-500 mt-0.5">
                Tổng tháng {month}/{year}:{" "}
                <strong className="text-slate-900">
                  {(stats?.total || 0).toLocaleString("vi-VN")} lượt
                </strong>
              </p>
            </div>

            <div className="flex items-center gap-2">
              <select
                value={month}
                onChange={(e) => setMonth(Number(e.target.value))}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 focus:border-[#1267CC] focus:outline-none"
              >
                {Array.from({ length: 12 }, (_, idx) => idx + 1).map((m) => (
                  <option key={m} value={m}>
                    Tháng {m}
                  </option>
                ))}
              </select>
              <select
                value={year}
                onChange={(e) => setYear(Number(e.target.value))}
                className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-semibold text-slate-700 focus:border-[#1267CC] focus:outline-none"
              >
                {Array.from({ length: 6 }, (_, idx) => now.getFullYear() - 3 + idx).map((y) => (
                  <option key={y} value={y}>
                    Năm {y}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className="mt-6">
            {loadingChart ? (
              <div className="h-52 flex items-center justify-center text-xs text-slate-400">
                Đang tải dữ liệu biểu đồ...
              </div>
            ) : (
              <div className="h-56 flex items-end gap-1 sm:gap-1.5 pt-6 pb-2 px-1 overflow-x-auto">
                {(stats?.days || []).map((d) => {
                  const pct = Math.max(6, Math.round((d.visits / maxVisits) * 100));
                  const isZero = d.visits === 0;
                  return (
                    <div
                      key={d.day}
                      className="group relative flex-1 min-w-[14px] flex flex-col items-center h-full justify-end"
                    >
                      <div className="opacity-0 group-hover:opacity-100 pointer-events-none absolute -top-7 whitespace-nowrap rounded-md bg-[#071B43] px-2 py-0.5 text-[10px] font-bold text-white shadow-md transition z-10">
                        {d.date}: {d.visits} lượt
                      </div>
                      <div
                        style={{ height: `${isZero ? 4 : pct}%` }}
                        className={`w-full rounded-t-md transition-all ${
                          isZero
                            ? "bg-slate-100"
                            : "bg-gradient-to-t from-[#1267CC] to-sky-400 group-hover:from-[#ED3447] group-hover:to-rose-400"
                        }`}
                      />
                      <span className="mt-1.5 text-[10px] font-medium text-slate-400">
                        {d.day}
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* Registration QR Cards */}
        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs flex flex-col justify-between">
          <div>
            <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
              <QrCode className="w-4 h-4 text-[#1267CC]" />
              Mã QR Biểu mẫu Nhanh
            </h2>
            <p className="text-xs text-slate-500 mt-0.5">
              Dùng để in ấn hoặc gửi khách hàng quét mở trang đăng ký trực tuyến.
            </p>

            <div className="mt-4 space-y-3.5">
              {[
                {
                  key: "phieu_dang_ky",
                  title: "Phiếu đăng ký tư vấn",
                  file: "qr-phieu-dang-ky-titkul.png",
                  data: summary?.qr_links?.phieu_dang_ky,
                },
                {
                  key: "dang_ky_tap_huan",
                  title: "Đăng ký tập huấn",
                  file: "qr-dang-ky-tap-huan-titkul.png",
                  data: summary?.qr_links?.dang_ky_tap_huan,
                },
              ].map((qr) => (
                <div
                  key={qr.key}
                  className="flex items-center gap-3.5 rounded-xl border border-slate-200 bg-slate-50/70 p-3"
                >
                  <div className="h-16 w-16 shrink-0 overflow-hidden rounded-lg border border-slate-200 bg-white p-1">
                    {qr.data?.preview_url ? (
                      <AuthenticatedImage
                        src={qr.data.preview_url}
                        alt={qr.title}
                        className="h-full w-full object-contain"
                      />
                    ) : (
                      <div className="h-full w-full flex items-center justify-center text-slate-300">
                        <QrCode className="w-6 h-6" />
                      </div>
                    )}
                  </div>
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-bold text-slate-900">{qr.title}</p>
                    <p className="text-[11px] font-mono text-slate-500 truncate">
                      {qr.data?.target_path || "/"}
                    </p>
                    {qr.data?.download_url && (
                      <button
                        type="button"
                        onClick={() =>
                          void downloadAuthenticatedFile(qr.data!.download_url, qr.file).catch(
                            (err) =>
                              toast.error(
                                err instanceof Error ? err.message : "Không tải được mã QR"
                              )
                          )
                        }
                        className="mt-1.5 inline-flex items-center gap-1 rounded-lg bg-white border border-slate-300 px-2.5 py-1 text-[11px] font-semibold text-slate-700 hover:bg-slate-100"
                      >
                        <Download className="w-3 h-3 text-[#1267CC]" /> Tải PNG chất lượng cao
                      </button>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* Latest Submissions */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        {[
          {
            title: "Đăng ký Tư vấn gần nhất",
            to: "/inbox/newsletter/dang-ky-tu-van",
            items: summary?.consultation.latest || [],
          },
          {
            title: "Đăng ký Tập huấn gần nhất",
            to: "/inbox/newsletter/dang-ky-tap-huan",
            items: summary?.training.latest || [],
          },
          {
            title: "Liên hệ mới từ Website",
            to: "/inbox/contact/contact",
            items: summary?.contact.latest || [],
          },
        ].map((box) => (
          <div
            key={box.title}
            className="rounded-2xl border border-slate-200/80 bg-white shadow-xs overflow-hidden flex flex-col"
          >
            <div className="flex items-center justify-between border-b border-slate-100 px-5 py-4">
              <h3 className="text-sm font-bold text-slate-900">{box.title}</h3>
              <Link
                to={box.to}
                className="text-xs font-semibold text-[#1267CC] hover:underline"
              >
                Tất cả
              </Link>
            </div>
            <div className="divide-y divide-slate-100 flex-1">
              {box.items.length === 0 ? (
                <p className="p-6 text-center text-xs text-slate-400">
                  Chưa có dữ liệu gửi về.
                </p>
              ) : (
                box.items.slice(0, 5).map((item, idx) => {
                  const unread = Number(item.hienthi || 0) === 0;
                  return (
                    <Link
                      key={String(item.id || idx)}
                      to={box.to}
                      className="flex items-start justify-between gap-3 px-5 py-3 hover:bg-slate-50 transition"
                    >
                      <div className="min-w-0">
                        <p className="text-xs font-bold text-slate-900 truncate flex items-center gap-1.5">
                          {unread && (
                            <span className="inline-block h-2 w-2 rounded-full bg-[#ED3447]" />
                          )}
                          {String(item.ten || item.email || "Khách hàng")}
                        </p>
                        <p className="text-[11px] text-slate-500 truncate">
                          {String(item.dienthoai || item.email || item.chude || item.tieude || "—")}
                        </p>
                      </div>
                      <span className="text-[10px] text-slate-400 whitespace-nowrap">
                        {formatUnixTime(item.ngaytao as number)}
                      </span>
                    </Link>
                  );
                })
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

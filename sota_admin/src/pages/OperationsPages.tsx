import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import {
  apiFetch,
  downloadAuthenticatedFile,
  formatCurrencyVND,
  formatUnixTime,
} from "../lib/api";
import { useApp } from "../context/AppContext";
import {
  Badge,
  MediaUploadField,
  Modal,
  Pagination,
  Switch,
} from "../components/UiKit";
import {
  ShoppingBag,
  Search,
  FileSpreadsheet,
  Eye,
  Trash2,
  MapPin,
  Plus,
  Edit3,
  BellRing,
  Send,
  Settings,
  Loader2,
} from "lucide-react";

const ORDER_STATUS_MAP: Record<number, { label: string; tone: "amber" | "blue" | "purple" | "green" | "red" }> = {
  1: { label: "Mới đặt", tone: "amber" },
  2: { label: "Đã xác nhận", tone: "blue" },
  3: { label: "Đang giao hàng", tone: "purple" },
  4: { label: "Đã giao", tone: "green" },
  5: { label: "Đã hủy", tone: "red" },
};

/* ============================================================================
 * 1. ORDERS MANAGEMENT PAGE
 * ========================================================================== */
export function OrdersPage() {
  const { toast, confirmAction, refreshNotifications } = useApp();

  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [statusFilter, setStatusFilter] = useState<string>("");
  const [keyword, setKeyword] = useState("");
  const [statusTotals, setStatusTotals] = useState<
    Record<string, { count: number; total: number }>
  >({});
  const [loading, setLoading] = useState(true);

  const [detailModal, setDetailModal] = useState<{
    item: Record<string, unknown>;
    details: Array<Record<string, unknown>>;
  } | null>(null);
  const [orderStatusEdit, setOrderStatusEdit] = useState(1);
  const [orderNoteEdit, setOrderNoteEdit] = useState("");
  const [savingOrder, setSavingOrder] = useState(false);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({
        page: String(page),
        page_size: "15",
      });
      if (statusFilter) qs.set("status", statusFilter);
      if (keyword.trim()) qs.set("keyword", keyword.trim());
      const res = await apiFetch<{
        items: Array<Record<string, unknown>>;
        total: number;
        status_totals: Record<string, { count: number; total: number }>;
      }>(`/api/orders?${qs.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
      setStatusTotals(res.status_totals || {});
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được danh sách đơn hàng");
    } finally {
      setLoading(false);
    }
  }, [page, statusFilter, keyword, toast]);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  const openOrder = async (id: number) => {
    try {
      const res = await apiFetch<{
        item: Record<string, unknown>;
        details: Array<Record<string, unknown>>;
      }>(`/api/orders/${id}`);
      setDetailModal(res);
      setOrderStatusEdit(Number(res.item.tinhtrang || 1));
      setOrderNoteEdit(String(res.item.ghichu || ""));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được chi tiết đơn hàng");
    }
  };

  const handleSaveOrder = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!detailModal) return;
    setSavingOrder(true);
    try {
      await apiFetch(`/api/orders/${Number(detailModal.item.id)}`, {
        method: "PATCH",
        json: { data: { tinhtrang: orderStatusEdit, ghichu: orderNoteEdit } },
      });
      toast.success("Đã cập nhật đơn hàng");
      setDetailModal(null);
      void loadOrders();
      void refreshNotifications();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Cập nhật đơn hàng thất bại");
    } finally {
      setSavingOrder(false);
    }
  };

  const handleDeleteOrder = async (id: number, code: string) => {
    const ok = await confirmAction({
      title: `Xóa đơn hàng ${code}`,
      description: "Chi tiết đơn hàng liên quan cũng sẽ bị xóa.",
      confirmLabel: "Xóa đơn hàng",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/orders/${id}`, { method: "DELETE" });
      toast.success("Đã xóa đơn hàng");
      void loadOrders();
      void refreshNotifications();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xóa đơn hàng thất bại");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC] flex items-center gap-1.5">
            <ShoppingBag className="w-3.5 h-3.5" /> Quản lý Giao dịch
          </p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">Đơn hàng</h1>
        </div>

        <button
          type="button"
          onClick={() =>
            void downloadAuthenticatedFile("/api/exports/orders.xlsx", "orders.xlsx").catch(
              (err) => toast.error(err instanceof Error ? err.message : "Không xuất được Excel")
            )
          }
          className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <FileSpreadsheet className="w-4 h-4 text-emerald-600" /> Xuất Excel Đơn hàng
        </button>
      </div>

      {/* Status KPI Pills */}
      <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
        {[1, 2, 3, 4, 5].map((st) => {
          const stat = statusTotals[String(st)] || { count: 0, total: 0 };
          const active = statusFilter === String(st);
          return (
            <button
              key={st}
              type="button"
              onClick={() => {
                setStatusFilter(active ? "" : String(st));
                setPage(1);
              }}
              className={`rounded-2xl border p-3.5 text-left transition ${
                active
                  ? "border-[#1267CC] bg-blue-50/50 ring-2 ring-[#1267CC]/20"
                  : "border-slate-200 bg-white hover:border-slate-300"
              }`}
            >
              <Badge tone={ORDER_STATUS_MAP[st].tone}>{ORDER_STATUS_MAP[st].label}</Badge>
              <p className="mt-2 text-lg font-extrabold text-slate-900">{stat.count} đơn</p>
              <p className="text-[11px] text-slate-500">
                {formatCurrencyVND(stat.total)}
              </p>
            </button>
          );
        })}
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4">
        <div className="relative max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => {
              setKeyword(e.target.value);
              setPage(1);
            }}
            placeholder="Tìm theo mã đơn hàng, họ tên, SĐT, email..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-4 py-2 text-xs focus:border-[#1267CC] focus:bg-white focus:outline-none"
          />
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-[11px] font-bold uppercase text-slate-500">
                <th className="py-3.5 px-4">Mã đơn</th>
                <th className="py-3.5 px-3">Khách hàng</th>
                <th className="py-3.5 px-3">Tổng giá</th>
                <th className="py-3.5 px-3">Trạng thái</th>
                <th className="py-3.5 px-3">Ngày đặt</th>
                <th className="py-3.5 px-5 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {loading ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-xs text-slate-400">
                    Đang tải đơn hàng...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={6} className="py-12 text-center text-xs text-slate-400">
                    Chưa có đơn hàng nào.
                  </td>
                </tr>
              ) : (
                items.map((row) => {
                  const id = Number(row.id);
                  const st = Number(row.tinhtrang || 1);
                  const stMeta = ORDER_STATUS_MAP[st] || {
                    label: `Trạng thái #${st}`,
                    tone: "blue" as const,
                  };
                  return (
                    <tr key={id} className="hover:bg-slate-50/70">
                      <td className="py-3.5 px-4 font-mono text-xs font-bold text-[#1267CC]">
                        {String(row.madonhang || `#${id}`)}
                      </td>
                      <td className="py-3.5 px-3">
                        <p className="font-bold text-slate-900">{String(row.hoten || "—")}</p>
                        <p className="text-xs text-slate-500">{String(row.dienthoai || "")}</p>
                      </td>
                      <td className="py-3.5 px-3 font-bold text-slate-900">
                        {formatCurrencyVND(row.tonggia as number)}
                      </td>
                      <td className="py-3.5 px-3">
                        <Badge tone={stMeta.tone}>{stMeta.label}</Badge>
                      </td>
                      <td className="py-3.5 px-3 text-xs text-slate-500">
                        {formatUnixTime(row.ngaytao as number)}
                      </td>
                      <td className="py-3.5 px-5 text-right">
                        <div className="inline-flex items-center gap-1">
                          <button
                            type="button"
                            onClick={() => void openOrder(id)}
                            className="rounded-lg p-1.5 text-[#1267CC] hover:bg-blue-50"
                          >
                            <Eye className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            onClick={() =>
                              void handleDeleteOrder(id, String(row.madonhang || `#${id}`))
                            }
                            className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                          >
                            <Trash2 className="w-4 h-4" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
        <Pagination page={page} pageSize={15} total={total} onPageChange={setPage} />
      </div>

      <Modal
        open={Boolean(detailModal)}
        onClose={() => setDetailModal(null)}
        title={
          detailModal
            ? `Đơn hàng ${String(detailModal.item.madonhang || `#${detailModal.item.id}`)}`
            : ""
        }
        maxWidth="max-w-2xl"
      >
        {detailModal && (
          <form onSubmit={handleSaveOrder} className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-4">
              <div>
                <span className="text-slate-400 block">Người nhận</span>
                <strong className="text-sm text-slate-900">
                  {String(detailModal.item.hoten || "—")}
                </strong>
              </div>
              <div>
                <span className="text-slate-400 block">Điện thoại</span>
                <strong className="text-sm text-slate-900">
                  {String(detailModal.item.dienthoai || "—")}
                </strong>
              </div>
              <div className="col-span-2">
                <span className="text-slate-400 block">Địa chỉ giao hàng</span>
                <span className="text-slate-800">
                  {String(detailModal.item.diachi || "—")}
                </span>
              </div>
              <div>
                <span className="text-slate-400 block">Tổng thanh toán</span>
                <strong className="text-base text-[#ED3447]">
                  {formatCurrencyVND(detailModal.item.tonggia as number)}
                </strong>
              </div>
            </div>

            {detailModal.details.length > 0 && (
              <div className="rounded-xl border border-slate-200 overflow-hidden">
                <table className="w-full text-left">
                  <thead className="bg-slate-50 border-b border-slate-100 text-[11px] font-bold text-slate-500">
                    <tr>
                      <th className="py-2 px-3">Sản phẩm</th>
                      <th className="py-2 px-3 text-center">SL</th>
                      <th className="py-2 px-3 text-right">Đơn giá</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {detailModal.details.map((d, i) => (
                      <tr key={String(d.id || i)}>
                        <td className="py-2 px-3 font-medium text-slate-800">
                          {String(d.ten || "Sản phẩm")}
                        </td>
                        <td className="py-2 px-3 text-center">{Number(d.soluong || 1)}</td>
                        <td className="py-2 px-3 text-right font-semibold">
                          {formatCurrencyVND((d.giamoi || d.gia) as number)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Cập nhật Tình trạng đơn
              </label>
              <select
                value={orderStatusEdit}
                onChange={(e) => setOrderStatusEdit(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 font-semibold"
              >
                {Object.entries(ORDER_STATUS_MAP).map(([k, v]) => (
                  <option key={k} value={Number(k)}>
                    {v.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block font-bold text-slate-700 mb-1">Ghi chú đơn hàng</label>
              <textarea
                rows={3}
                value={orderNoteEdit}
                onChange={(e) => setOrderNoteEdit(e.target.value)}
                className="w-full rounded-xl border border-slate-300 p-2.5"
              />
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setDetailModal(null)}
                className="rounded-xl border border-slate-300 px-4 py-2 font-semibold"
              >
                Đóng
              </button>
              <button
                type="submit"
                disabled={savingOrder}
                className="rounded-xl bg-[#1267CC] px-5 py-2 font-bold text-white"
              >
                Lưu đơn hàng
              </button>
            </div>
          </form>
        )}
      </Modal>
    </div>
  );
}

/* ============================================================================
 * 2. PLACES MANAGEMENT PAGE (City, District, Wards, Street)
 * ========================================================================== */
export function PlacesPage() {
  const { level = "city" } = useParams<{ level: string }>();
  const navigate = useNavigate();
  const { config, toast, confirmAction } = useApp();

  const levelMeta = config?.modules?.places?.levels?.[level];
  const titleMain = levelMeta?.title_main || `Địa điểm (${level})`;

  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [ten, setTen] = useState("");
  const [stt, setStt] = useState(1);
  const [hienthi, setHienthi] = useState(1);

  const loadPlaces = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({
        page: String(page),
        page_size: "25",
      });
      if (search.trim()) qs.set("search", search.trim());
      const res = await apiFetch<{
        items: Array<Record<string, unknown>>;
        total: number;
      }>(`/api/resources/${level}?${qs.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được danh mục địa điểm");
    } finally {
      setLoading(false);
    }
  }, [level, page, search, toast]);

  useEffect(() => {
    setPage(1);
  }, [level]);

  useEffect(() => {
    void loadPlaces();
  }, [loadPlaces]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      const data = { ten: ten.trim(), stt, hienthi };
      if (editingId) {
        await apiFetch(`/api/resources/${level}/${editingId}`, {
          method: "PATCH",
          json: { data },
        });
        toast.success("Đã cập nhật địa điểm");
      } else {
        await apiFetch(`/api/resources/${level}`, {
          method: "POST",
          json: { data },
        });
        toast.success("Đã thêm địa điểm");
      }
      setModalOpen(false);
      void loadPlaces();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu địa điểm thất bại");
    }
  };

  const handleDelete = async (id: number, name: string) => {
    const ok = await confirmAction({
      title: `Xóa ${name}`,
      description: "Bạn có chắc muốn xóa mục địa điểm này?",
      confirmLabel: "Xóa",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/resources/${level}/${id}`, { method: "DELETE" });
      toast.success("Đã xóa địa điểm");
      void loadPlaces();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xóa thất bại");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC] flex items-center gap-1.5">
            <MapPin className="w-3.5 h-3.5" /> Danh mục Hành chính 4 cấp
          </p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">{titleMain}</h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1">
            {[
              { k: "city", l: "Tỉnh/Thành" },
              { k: "district", l: "Quận/Huyện" },
              { k: "wards", l: "Phường/Xã" },
              { k: "street", l: "Đường/Phố" },
            ].map((t) => (
              <button
                key={t.k}
                type="button"
                onClick={() => navigate(`/places/${t.k}`)}
                className={`rounded-lg px-3 py-1.5 text-xs font-bold ${
                  level === t.k ? "bg-[#071B43] text-white" : "text-slate-600"
                }`}
              >
                {t.l}
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() => {
              setEditingId(null);
              setTen("");
              setStt(1);
              setHienthi(1);
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-bold text-white"
          >
            <Plus className="w-4 h-4" /> Thêm mới
          </button>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white p-4">
        <input
          type="text"
          value={search}
          onChange={(e) => {
            setSearch(e.target.value);
            setPage(1);
          }}
          placeholder="Tìm kiếm tên địa điểm..."
          className="w-full max-w-md rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2 text-xs"
        />
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-[11px] font-bold uppercase text-slate-500">
              <th className="py-3.5 px-4 w-20">ID</th>
              <th className="py-3.5 px-3">Tên địa điểm</th>
              <th className="py-3.5 px-3 text-center">Hiển thị</th>
              <th className="py-3.5 px-5 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-sm">
            {loading ? (
              <tr>
                <td colSpan={4} className="py-12 text-center text-xs text-slate-400">
                  Đang tải dữ liệu...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={4} className="py-12 text-center text-xs text-slate-400">
                  Không có bản ghi nào.
                </td>
              </tr>
            ) : (
              items.map((row) => {
                const id = Number(row.id);
                return (
                  <tr key={id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 font-mono text-xs text-slate-400">#{id}</td>
                    <td className="py-3 px-3 font-bold text-slate-900">
                      {String(row.ten || `#${id}`)}
                    </td>
                    <td className="py-3 px-3 text-center">
                      <Badge tone={Number(row.hienthi ?? 1) > 0 ? "green" : "neutral"}>
                        {Number(row.hienthi ?? 1) > 0 ? "Hiển thị" : "Ẩn"}
                      </Badge>
                    </td>
                    <td className="py-3 px-5 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(id);
                            setTen(String(row.ten || ""));
                            setStt(Number(row.stt || 1));
                            setHienthi(Number(row.hienthi ?? 1));
                            setModalOpen(true);
                          }}
                          className="rounded-lg p-1.5 text-[#1267CC] hover:bg-blue-50"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(id, String(row.ten || `#${id}`))}
                          className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
        <Pagination page={page} pageSize={25} total={total} onPageChange={setPage} />
      </div>

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingId ? `Sửa địa điểm #${editingId}` : `Thêm ${titleMain}`}
      >
        <form onSubmit={handleSave} className="space-y-4 text-xs">
          <div>
            <label className="block font-bold text-slate-700 mb-1">Tên địa điểm</label>
            <input
              type="text"
              required
              value={ten}
              onChange={(e) => setTen(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
            />
          </div>
          <div className="flex items-center justify-between">
            <span className="font-bold text-slate-700">Hiển thị</span>
            <Switch checked={hienthi > 0} onChange={(n) => setHienthi(n ? 1 : 0)} />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 font-semibold"
            >
              Hủy
            </button>
            <button
              type="submit"
              className="rounded-xl bg-[#1267CC] px-5 py-2 font-bold text-white"
            >
              Lưu
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

/* ============================================================================
 * 3. ONESIGNAL PUSH NOTIFICATIONS PAGE
 * ========================================================================== */
export function OneSignalPage() {
  const { toast, confirmAction } = useApp();

  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [loading, setLoading] = useState(true);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [form, setForm] = useState({
    name: "",
    link: "",
    description: "",
    photo: "",
  });

  const [settingsOpen, setSettingsOpen] = useState(false);
  const [appId, setAppId] = useState("");
  const [restApiKey, setRestApiKey] = useState("");
  const [apiKeyHint, setApiKeyHint] = useState("");
  const [savingSettings, setSavingSettings] = useState(false);

  const loadPush = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{ items: Array<Record<string, unknown>> }>(
        "/api/resources/pushonesignal?page=1&page_size=50"
      );
      setItems(res.items || []);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được danh sách thông báo đẩy");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void loadPush();
  }, [loadPush]);

  const openSettings = async () => {
    try {
      const res = await apiFetch<{
        app_id: string;
        has_rest_api_key: boolean;
        api_key_hint: string;
      }>("/api/admin/onesignal-settings");
      setAppId(res.app_id || "");
      setApiKeyHint(res.api_key_hint || "");
      setRestApiKey("");
      setSettingsOpen(true);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đọc được cấu hình OneSignal");
    }
  };

  const handleSaveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingSettings(true);
    try {
      const res = await apiFetch<{ api_key_hint: string }>(
        "/api/admin/onesignal-settings",
        {
          method: "PUT",
          json: {
            app_id: appId.trim(),
            rest_api_key: restApiKey.trim() || null,
          },
        }
      );
      setApiKeyHint(res.api_key_hint || "");
      toast.success("Đã mã hóa và lưu khóa OneSignal");
      setSettingsOpen(false);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu cấu hình OneSignal thất bại");
    } finally {
      setSavingSettings(false);
    }
  };

  const handleSaveItem = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      if (editingId) {
        await apiFetch(`/api/resources/pushonesignal/${editingId}`, {
          method: "PATCH",
          json: { data: form },
        });
      } else {
        await apiFetch("/api/resources/pushonesignal", {
          method: "POST",
          json: { data: { ...form, stt: 1 } },
        });
      }
      toast.success("Đã lưu mẫu thông báo đẩy");
      setModalOpen(false);
      void loadPush();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu thất bại");
    }
  };

  const handleSendPush = async (id: number, title: string) => {
    const ok = await confirmAction({
      title: "Phát thông báo đẩy tới tất cả thuê bao",
      description: `Gửi thông báo "${title}" qua OneSignal ngay bây giờ?`,
      confirmLabel: "Gửi ngay",
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/admin/onesignal/${id}/send`, { method: "POST" });
      toast.success("Đã phát thông báo OneSignal thành công");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Gửi thông báo đẩy thất bại");
    }
  };

  const handleDelete = async (id: number) => {
    const ok = await confirmAction({
      title: "Xóa thông báo đẩy",
      description: "Xác nhận xóa mẫu thông báo này?",
      confirmLabel: "Xóa",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/resources/pushonesignal/${id}`, { method: "DELETE" });
      toast.success("Đã xóa thông báo");
      void loadPush();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xóa thất bại");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC] flex items-center gap-1.5">
            <BellRing className="w-3.5 h-3.5" /> Web Push Notifications
          </p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">
            Thông báo đẩy OneSignal
          </h1>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => void openSettings()}
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Settings className="w-4 h-4 text-[#1267CC]" /> Khóa API OneSignal
          </button>
          <button
            type="button"
            onClick={() => {
              setEditingId(null);
              setForm({ name: "", link: "", description: "", photo: "" });
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-bold text-white"
          >
            <Plus className="w-4 h-4" /> Tạo thông báo mới
          </button>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-[11px] font-bold uppercase text-slate-500">
              <th className="py-3.5 px-4">Tiêu đề</th>
              <th className="py-3.5 px-3">Nội dung</th>
              <th className="py-3.5 px-3">Liên kết đích</th>
              <th className="py-3.5 px-5 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-sm">
            {loading ? (
              <tr>
                <td colSpan={4} className="py-12 text-center text-xs text-slate-400">
                  Đang tải...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={4} className="py-12 text-center text-xs text-slate-400">
                  Chưa có mẫu thông báo đẩy nào.
                </td>
              </tr>
            ) : (
              items.map((row) => {
                const id = Number(row.id);
                return (
                  <tr key={id} className="hover:bg-slate-50/70">
                    <td className="py-3.5 px-4 font-bold text-slate-900">
                      {String(row.name || `#${id}`)}
                    </td>
                    <td className="py-3.5 px-3 text-xs text-slate-600 max-w-md">
                      {String(row.description || "—")}
                    </td>
                    <td className="py-3.5 px-3 text-xs text-[#1267CC] font-mono">
                      {String(row.link || "/")}
                    </td>
                    <td className="py-3.5 px-5 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1.5">
                        <button
                          type="button"
                          onClick={() =>
                            void handleSendPush(id, String(row.name || `#${id}`))
                          }
                          className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1 text-xs font-bold text-white hover:bg-emerald-700"
                        >
                          <Send className="w-3 h-3" /> Đẩy ngay
                        </button>
                        <button
                          type="button"
                          onClick={() => {
                            setEditingId(id);
                            setForm({
                              name: String(row.name || ""),
                              link: String(row.link || ""),
                              description: String(row.description || ""),
                              photo: String(row.photo || ""),
                            });
                            setModalOpen(true);
                          }}
                          className="rounded-lg p-1.5 text-[#1267CC] hover:bg-blue-50"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(id)}
                          className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })
            )}
          </tbody>
        </table>
      </div>

      {/* Create/Edit Push Modal */}
      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingId ? `Sửa thông báo #${editingId}` : "Tạo mẫu thông báo đẩy"}
      >
        <form onSubmit={handleSaveItem} className="space-y-4 text-xs">
          <MediaUploadField
            bucket="sync"
            value={form.photo}
            onChange={(fn) => setForm((p) => ({ ...p, photo: fn }))}
            label="Ảnh biểu tượng (upload/sync)"
          />
          <div>
            <label className="block font-bold text-slate-700 mb-1">Tiêu đề thông báo</label>
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm((p) => ({ ...p, name: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block font-bold text-slate-700 mb-1">Liên kết khi nhấp</label>
            <input
              type="url"
              value={form.link}
              onChange={(e) => setForm((p) => ({ ...p, link: e.target.value }))}
              placeholder="https://titkul.vn/..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2"
            />
          </div>
          <div>
            <label className="block font-bold text-slate-700 mb-1">Nội dung ngắn</label>
            <textarea
              rows={3}
              required
              value={form.description}
              onChange={(e) => setForm((p) => ({ ...p, description: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 p-2.5"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 font-semibold"
            >
              Hủy
            </button>
            <button
              type="submit"
              className="rounded-xl bg-[#1267CC] px-5 py-2 font-bold text-white"
            >
              Lưu mẫu
            </button>
          </div>
        </form>
      </Modal>

      {/* OneSignal Settings Modal */}
      <Modal
        open={settingsOpen}
        onClose={() => setSettingsOpen(false)}
        title="Cấu hình OneSignal App ID & REST API Key"
        subtitle="Khóa bí mật được mã hóa AES-GCM (SAI1) an toàn trên máy chủ"
      >
        <form onSubmit={handleSaveSettings} className="space-y-4 text-xs">
          <div>
            <label className="block font-bold text-slate-700 mb-1">
              OneSignal App ID (UUID 36 ký tự)
            </label>
            <input
              type="text"
              value={appId}
              onChange={(e) => setAppId(e.target.value)}
              placeholder="xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 font-mono"
            />
          </div>
          <div>
            <label className="block font-bold text-slate-700 mb-1">
              REST API Key {apiKeyHint ? `(Đang lưu: ${apiKeyHint})` : ""}
            </label>
            <input
              type="password"
              value={restApiKey}
              onChange={(e) => setRestApiKey(e.target.value)}
              placeholder="Để trống nếu giữ nguyên khóa hiện tại"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 font-mono"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setSettingsOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 font-semibold"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={savingSettings}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 font-bold text-white"
            >
              {savingSettings && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Lưu cấu hình
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { apiFetch, downloadAuthenticatedFile, formatUnixTime } from "../lib/api";
import { useApp } from "../context/AppContext";
import { Badge, Modal, Pagination } from "../components/UiKit";
import { RichTextEditor } from "../components/RichTextEditor";
import {
  Mail,
  Search,
  Send,
  FileSpreadsheet,
  CheckCircle2,
  Trash2,
  Eye,
  Plus,
  Loader2,
  Paperclip,
} from "lucide-react";

const NEWSLETTER_STATUS_LABELS: Record<number, string> = {
  0: "Chưa xử lý",
  1: "Đã xem",
  2: "Đã liên hệ",
  3: "Đã hoàn tất",
};

export function InboxPage() {
  const { resource = "newsletter", type = "dang-ky-tu-van" } = useParams<{
    resource: string;
    type: string;
  }>();
  const { config, toast, confirmAction, refreshNotifications } = useApp();

  const isNewsletter = resource === "newsletter";
  const typeMeta = isNewsletter
    ? config?.modules?.inbox?.newsletter?.types?.[type]
    : config?.modules?.inbox?.contact?.types?.[type];
  const pageTitle = String(
    typeMeta?.title_main || (isNewsletter ? `Đăng ký (${type})` : "Liên hệ khách hàng")
  );
  const canExportExcel =
    isNewsletter && (type === "dang-ky-tu-van" || type === "dang-ky-tap-huan");

  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 15;
  const [search, setSearch] = useState("");
  const [unreadOnly, setUnreadOnly] = useState(false);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);

  // View / Edit Modal
  const [activeItem, setActiveItem] = useState<Record<string, unknown> | null>(null);
  const [editStatus, setEditStatus] = useState(1);
  const [editNote, setEditNote] = useState("");
  const [savingDetail, setSavingDetail] = useState(false);

  // Add Subscriber Modal
  const [createOpen, setCreateOpen] = useState(false);
  const [newSub, setNewSub] = useState({
    ten: "",
    email: "",
    dienthoai: "",
    chude: "",
    diachi: "",
    noidung: "",
  });
  const [creating, setCreating] = useState(false);

  // Batch Email Composer Modal
  const [emailModalOpen, setEmailModalOpen] = useState(false);
  const [emailSubject, setEmailSubject] = useState("");
  const [emailHtml, setEmailHtml] = useState(
    "<p>Xin chào <strong>{{ten}}</strong>,</p><p>Cảm ơn Quý khách đã quan tâm đến giải pháp của TITKUL.</p>"
  );
  const [emailAttachment, setEmailAttachment] = useState<File | null>(null);
  const [sendingEmail, setSendingEmail] = useState(false);

  const loadInbox = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({
        type,
        page: String(page),
        page_size: String(pageSize),
      });
      if (search.trim()) qs.set("search", search.trim());
      if (unreadOnly) qs.set("unread_only", "true");
      const res = await apiFetch<{
        items: Array<Record<string, unknown>>;
        total: number;
      }>(`/api/inbox/${isNewsletter ? "newsletter" : "contact"}?${qs.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
      setSelectedIds([]);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được hộp thư");
    } finally {
      setLoading(false);
    }
  }, [isNewsletter, type, page, search, unreadOnly, toast]);

  useEffect(() => {
    setPage(1);
    setSelectedIds([]);
  }, [resource, type]);

  useEffect(() => {
    void loadInbox();
  }, [loadInbox]);

  const handleAcknowledge = async (id: number) => {
    try {
      await apiFetch(
        `/api/inbox/newsletter/${id}/acknowledge?type=${encodeURIComponent(type)}`,
        { method: "POST" }
      );
      toast.success("Đã đánh dấu đã xem");
      void loadInbox();
      void refreshNotifications();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Thao tác thất bại");
    }
  };

  const openDetail = (row: Record<string, unknown>) => {
    setActiveItem(row);
    setEditStatus(Number(row.tinhtrang || 1));
    setEditNote(String(row.ghichu || ""));
  };

  const handleSaveDetail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!activeItem) return;
    setSavingDetail(true);
    try {
      await apiFetch(
        `/api/inbox/${isNewsletter ? "newsletter" : "contact"}/${Number(
          activeItem.id
        )}?type=${encodeURIComponent(type)}`,
        {
          method: "PATCH",
          json: {
            data: {
              hienthi: 1,
              tinhtrang: editStatus,
              ghichu: editNote,
            },
          },
        }
      );
      toast.success("Đã cập nhật trạng thái xử lý");
      setActiveItem(null);
      void loadInbox();
      void refreshNotifications();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Cập nhật thất bại");
    } finally {
      setSavingDetail(false);
    }
  };

  const handleCreateSubscriber = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      await apiFetch(`/api/inbox/newsletter?type=${encodeURIComponent(type)}`, {
        method: "POST",
        json: { data: newSub },
      });
      toast.success("Đã thêm người đăng ký mới");
      setCreateOpen(false);
      setNewSub({
        ten: "",
        email: "",
        dienthoai: "",
        chude: "",
        diachi: "",
        noidung: "",
      });
      void loadInbox();
      void refreshNotifications();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thêm được bản ghi");
    } finally {
      setCreating(false);
    }
  };

  const handleDeleteSelected = async (idsToDelete: number[]) => {
    if (idsToDelete.length === 0) return;
    const ok = await confirmAction({
      title: `Xóa ${idsToDelete.length} mục hộp thư`,
      description: "Dữ liệu đã xóa không thể khôi phục.",
      confirmLabel: "Xóa vĩnh viễn",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/inbox/${isNewsletter ? "newsletter" : "contact"}`, {
        method: "DELETE",
        json: { type, ids: idsToDelete },
      });
      toast.success(`Đã xóa ${idsToDelete.length} mục`);
      void loadInbox();
      void refreshNotifications();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xóa thất bại");
    }
  };

  const handleSendBatchEmail = async (e: React.FormEvent) => {
    e.preventDefault();
    if (selectedIds.length === 0) {
      toast.error("Vui lòng chọn ít nhất 1 người nhận trong bảng");
      return;
    }
    setSendingEmail(true);
    try {
      const fd = new FormData();
      fd.append("type", type);
      fd.append("ids", JSON.stringify(selectedIds));
      fd.append("subject", emailSubject.trim());
      fd.append("html_body", emailHtml);
      if (emailAttachment) {
        fd.append("file", emailAttachment);
      }
      const res = await apiFetch<{
        sent: number;
        skipped_no_email: number;
        failed: unknown[];
      }>("/api/inbox/newsletter/send-email", {
        method: "POST",
        body: fd,
      });
      toast.success(
        `Đã gửi thành công ${res.sent} email (Bỏ qua không có email: ${res.skipped_no_email})`
      );
      setEmailModalOpen(false);
      setEmailAttachment(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Gửi email hàng loạt thất bại");
    } finally {
      setSendingEmail(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC]">
            Hộp thư & Chăm sóc Khách hàng • {type}
          </p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">{pageTitle}</h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {canExportExcel && (
            <button
              type="button"
              onClick={() =>
                void downloadAuthenticatedFile(
                  `/api/exports/newsletter.xlsx?type=${encodeURIComponent(type)}`,
                  `${type}.xlsx`
                ).catch((err) =>
                  toast.error(err instanceof Error ? err.message : "Không xuất được Excel")
                )
              }
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <FileSpreadsheet className="w-4 h-4 text-emerald-600" /> Xuất Excel
            </button>
          )}

          {isNewsletter && (
            <button
              type="button"
              onClick={() => {
                if (selectedIds.length === 0) {
                  toast.info("Hãy tích chọn các khách hàng trong danh sách bên dưới trước khi gửi Email.");
                  return;
                }
                setEmailModalOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#071B43] px-3.5 py-2 text-xs font-bold text-white hover:bg-slate-800"
            >
              <Send className="w-3.5 h-3.5 text-sky-300" />
              Gửi Email Hàng loạt ({selectedIds.length})
            </button>
          )}

          {selectedIds.length > 0 && (
            <button
              type="button"
              onClick={() => void handleDeleteSelected(selectedIds)}
              className="inline-flex items-center gap-1.5 rounded-xl border border-rose-200 bg-rose-50 px-3.5 py-2 text-xs font-bold text-rose-700 hover:bg-rose-100"
            >
              <Trash2 className="w-4 h-4" /> Xóa ({selectedIds.length})
            </button>
          )}

          {isNewsletter && (
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-bold text-white hover:bg-blue-700"
            >
              <Plus className="w-4 h-4" /> Thêm mới
            </button>
          )}
        </div>
      </div>

      {/* Filters */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs flex flex-wrap items-center gap-3">
        <div className="relative flex-1 min-w-[240px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            placeholder="Tìm họ tên, email, số điện thoại, đơn vị..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-4 py-2 text-xs focus:border-[#1267CC] focus:bg-white focus:outline-none"
          />
        </div>

        <label className="inline-flex items-center gap-2 text-xs font-semibold text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={unreadOnly}
            onChange={(e) => {
              setUnreadOnly(e.target.checked);
              setPage(1);
            }}
            className="rounded border-slate-300"
          />
          Chỉ hiện mục chưa đọc
        </label>
      </div>

      {/* Table */}
      <div className="rounded-2xl border border-slate-200/80 bg-white shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50 text-[11px] font-bold uppercase text-slate-500">
                <th className="py-3.5 pl-4 pr-2 w-10">
                  <input
                    type="checkbox"
                    checked={items.length > 0 && selectedIds.length === items.length}
                    onChange={(e) =>
                      setSelectedIds(
                        e.target.checked ? items.map((r) => Number(r.id)) : []
                      )
                    }
                    className="rounded border-slate-300"
                  />
                </th>
                <th className="py-3.5 px-3">Khách hàng</th>
                <th className="py-3.5 px-3">Liên hệ</th>
                <th className="py-3.5 px-3">Chủ đề / Nội dung</th>
                <th className="py-3.5 px-3">Trạng thái</th>
                <th className="py-3.5 px-3">Thời gian</th>
                <th className="py-3.5 pl-3 pr-5 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {loading ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-xs text-slate-400">
                    Đang tải hộp thư...
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={7} className="py-12 text-center text-xs text-slate-400">
                    Không có thư / đăng ký nào.
                  </td>
                </tr>
              ) : (
                items.map((row) => {
                  const id = Number(row.id);
                  const unread = Number(row.hienthi || 0) === 0;
                  const stVal = Number(row.tinhtrang || 0);
                  return (
                    <tr
                      key={id}
                      className={`hover:bg-slate-50/80 ${unread ? "bg-blue-50/30" : ""}`}
                    >
                      <td className="py-3 pl-4 pr-2">
                        <input
                          type="checkbox"
                          checked={selectedIds.includes(id)}
                          onChange={(e) =>
                            setSelectedIds((prev) =>
                              e.target.checked
                                ? [...prev, id]
                                : prev.filter((i) => i !== id)
                            )
                          }
                          className="rounded border-slate-300"
                        />
                      </td>
                      <td className="py-3 px-3 max-w-[200px]">
                        <div className="flex items-center gap-1.5 font-bold text-slate-900">
                          {unread && (
                            <span className="h-2 w-2 rounded-full bg-[#ED3447] shrink-0" />
                          )}
                          <span className="truncate break-all" title={String(row.ten || "")}>
                            {String(row.ten || "Khách đăng ký")}
                          </span>
                        </div>
                        {row.diachi ? (
                          <p className="text-[11px] text-slate-500 truncate max-w-[190px]">
                            {String(row.diachi)}
                          </p>
                        ) : null}
                      </td>
                      <td className="py-3 px-3 text-xs text-slate-600 max-w-[190px]">
                        {row.email ? (
                          <div className="font-medium truncate" title={String(row.email)}>
                            {String(row.email)}
                          </div>
                        ) : null}
                        {row.dienthoai ? (
                          <div className="truncate">{String(row.dienthoai)}</div>
                        ) : null}
                      </td>
                      <td className="py-3 px-3 max-w-xs text-xs">
                        {row.chude || row.tieude ? (
                          <p className="font-bold text-slate-800 truncate">
                            {String(row.chude || row.tieude)}
                          </p>
                        ) : null}
                        <p className="text-slate-500 line-clamp-2">
                          {String(row.noidung || "—")}
                        </p>
                      </td>
                      <td className="py-3 px-3">
                        <Badge
                          tone={
                            unread
                              ? "red"
                              : stVal >= 3
                              ? "green"
                              : stVal >= 1
                              ? "blue"
                              : "neutral"
                          }
                        >
                          {unread
                            ? "Mới (Chưa đọc)"
                            : NEWSLETTER_STATUS_LABELS[stVal] || "Đã đọc"}
                        </Badge>
                      </td>
                      <td className="py-3 px-3 text-xs text-slate-500 whitespace-nowrap">
                        {formatUnixTime(row.ngaytao as number)}
                      </td>
                      <td className="py-3 pl-3 pr-5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1">
                          {isNewsletter && unread && (
                            <button
                              type="button"
                              title="Đánh dấu đã xem"
                              onClick={() => void handleAcknowledge(id)}
                              className="rounded-lg p-1.5 text-emerald-600 hover:bg-emerald-50"
                            >
                              <CheckCircle2 className="w-4 h-4" />
                            </button>
                          )}
                          <button
                            type="button"
                            title="Xem & Cập nhật"
                            onClick={() => openDetail(row)}
                            className="rounded-lg p-1.5 text-[#1267CC] hover:bg-blue-50"
                          >
                            <Eye className="w-4 h-4" />
                          </button>
                          <button
                            type="button"
                            title="Xóa"
                            onClick={() => void handleDeleteSelected([id])}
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
        <Pagination page={page} pageSize={pageSize} total={total} onPageChange={setPage} />
      </div>

      {/* View & Process Modal */}
      <Modal
        open={Boolean(activeItem)}
        onClose={() => setActiveItem(null)}
        title={activeItem ? `Chi tiết phiếu #${activeItem.id}` : ""}
      >
        {activeItem && (
          <form onSubmit={handleSaveDetail} className="space-y-4 text-xs">
            <div className="grid grid-cols-2 gap-3 rounded-xl bg-slate-50 border border-slate-200 p-4">
              <div>
                <span className="text-slate-400 block">Họ tên</span>
                <strong className="text-slate-900 text-sm">
                  {String(activeItem.ten || "—")}
                </strong>
              </div>
              <div>
                <span className="text-slate-400 block">Điện thoại</span>
                <strong className="text-slate-900 text-sm">
                  {String(activeItem.dienthoai || "—")}
                </strong>
              </div>
              <div>
                <span className="text-slate-400 block">Email</span>
                <strong className="text-slate-900">{String(activeItem.email || "—")}</strong>
              </div>
              <div>
                <span className="text-slate-400 block">Đơn vị / Chủ đề</span>
                <strong className="text-slate-900">
                  {String(activeItem.chude || activeItem.tieude || "—")}
                </strong>
              </div>
              <div className="col-span-2">
                <span className="text-slate-400 block">Địa chỉ</span>
                <span className="text-slate-800">{String(activeItem.diachi || "—")}</span>
              </div>
              <div className="col-span-2">
                <span className="text-slate-400 block">Nội dung gửi</span>
                <p className="mt-1 whitespace-pre-line text-slate-800 bg-white rounded-lg p-2.5 border border-slate-200">
                  {String(activeItem.noidung || "—")}
                </p>
              </div>
            </div>

            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Tình trạng xử lý
              </label>
              <select
                value={editStatus}
                onChange={(e) => setEditStatus(Number(e.target.value))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 font-semibold"
              >
                <option value={1}>Đã xem</option>
                <option value={2}>Đã liên hệ</option>
                <option value={3}>Đã hoàn tất tư vấn / tập huấn</option>
              </select>
            </div>

            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Ghi chú nội bộ
              </label>
              <textarea
                rows={3}
                value={editNote}
                onChange={(e) => setEditNote(e.target.value)}
                placeholder="Ghi chú kết quả trao đổi với khách hàng..."
                className="w-full rounded-xl border border-slate-300 p-3"
              />
            </div>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setActiveItem(null)}
                className="rounded-xl border border-slate-300 px-4 py-2 font-semibold text-slate-700"
              >
                Đóng
              </button>
              <button
                type="submit"
                disabled={savingDetail}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 font-bold text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {savingDetail && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                Lưu trạng thái
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Add Subscriber Modal */}
      <Modal
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title={`Thêm bản ghi mới vào ${pageTitle}`}
      >
        <form onSubmit={handleCreateSubscriber} className="space-y-3 text-xs">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block font-bold text-slate-700 mb-1">Họ tên</label>
              <input
                type="text"
                value={newSub.ten}
                onChange={(e) => setNewSub((p) => ({ ...p, ten: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">Điện thoại</label>
              <input
                type="text"
                value={newSub.dienthoai}
                onChange={(e) => setNewSub((p) => ({ ...p, dienthoai: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
          </div>
          <div>
            <label className="block font-bold text-slate-700 mb-1">
              Email <span className="text-rose-600">*</span>
            </label>
            <input
              type="email"
              required
              value={newSub.email}
              onChange={(e) => setNewSub((p) => ({ ...p, email: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2"
            />
          </div>
          <div>
            <label className="block font-bold text-slate-700 mb-1">
              Đơn vị / Trường học
            </label>
            <input
              type="text"
              value={newSub.chude}
              onChange={(e) => setNewSub((p) => ({ ...p, chude: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2"
            />
          </div>
          <div>
            <label className="block font-bold text-slate-700 mb-1">Nội dung ghi chú</label>
            <textarea
              rows={3}
              value={newSub.noidung}
              onChange={(e) => setNewSub((p) => ({ ...p, noidung: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 p-2.5"
            />
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 font-semibold"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={creating}
              className="rounded-xl bg-[#1267CC] px-5 py-2 font-bold text-white"
            >
              Lưu bản ghi
            </button>
          </div>
        </form>
      </Modal>

      {/* Batch Email Composer Modal */}
      <Modal
        open={emailModalOpen}
        onClose={() => setEmailModalOpen(false)}
        title={`Gửi Email Hàng loạt (${selectedIds.length} người nhận đã chọn)`}
        subtitle="Hỗ trợ cá nhân hóa tên người nhận bằng biến {{ten}} và đính kèm tài liệu ≤ 10MB"
        maxWidth="max-w-3xl"
      >
        <form onSubmit={handleSendBatchEmail} className="space-y-4">
          {!config?.runtime_flags?.smtp_configured && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              Lưu ý: Máy chủ SMTP hiện chưa được cấu hình đầy đủ. Hãy cấu hình tại mục{" "}
              <strong>Cấu hình Hệ thống → Máy chủ Email (SMTP)</strong> trước khi gửi.
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Tiêu đề Email (Subject) <span className="text-rose-600">*</span>
            </label>
            <input
              type="text"
              required
              maxLength={200}
              value={emailSubject}
              onChange={(e) => setEmailSubject(e.target.value)}
              placeholder="VD: Thông tin tài liệu giới thiệu giải pháp TITKUL..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
            />
          </div>

          <RichTextEditor
            label="Nội dung Email HTML (Dùng {{ten}} để tự động thay bằng tên khách hàng)"
            value={emailHtml}
            onChange={setEmailHtml}
            defaultKeyword={emailSubject}
            minHeight="220px"
          />

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1 flex items-center gap-1.5">
              <Paperclip className="w-3.5 h-3.5 text-[#1267CC]" />
              Tệp đính kèm (Tùy chọn: PDF, Word, Excel, PowerPoint, ZIP, Ảnh ≤ 10MB)
            </label>
            <input
              type="file"
              accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip,.jpg,.jpeg,.png,.webp"
              onChange={(e) => setEmailAttachment(e.target.files?.[0] || null)}
              className="w-full rounded-xl border border-slate-300 p-2 text-xs"
            />
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setEmailModalOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={sendingEmail}
              className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {sendingEmail ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Mail className="w-4 h-4" />
              )}
              Gửi {selectedIds.length} Email cá nhân hóa
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

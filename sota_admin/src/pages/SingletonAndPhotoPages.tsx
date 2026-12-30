import React, { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { apiFetch } from "../lib/api";
import { useApp } from "../context/AppContext";
import {
  AuthenticatedImage,
  Badge,
  MediaUploadField,
  Modal,
  Pagination,
  Switch,
} from "../components/UiKit";
import { RichTextEditor } from "../components/RichTextEditor";
import {
  Save,
  Loader2,
  Globe,
  Plus,
  Edit3,
  Trash2,
  ExternalLink,
  Stamp,
} from "lucide-react";

/* ============================================================================
 * 1. SINGLETON PAGE (Static Pages & SEO Pages)
 * ========================================================================== */
export function SingletonPage() {
  const { resource = "static", type = "gioi-thieu" } = useParams<{
    resource: string;
    type: string;
  }>();
  const { config, toast } = useApp();

  const isSeoPage = resource === "seopage";
  const staticCfg = !isSeoPage ? config?.modules?.static?.[type] : undefined;
  const seopageCfg = config?.modules?.seopage;

  const pageTitle = isSeoPage
    ? `SEO Trang: ${seopageCfg?.pages?.[type] || type}`
    : String(staticCfg?.title_main || type);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState<Record<string, unknown>>({
    tenvi: "",
    motavi: "",
    noidungvi: "",
    photo: "",
    taptin: "",
    hienthi: 1,
    titlevi: "",
    keywordsvi: "",
    descriptionvi: "",
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{ item: Record<string, unknown> | null }>(
        `/api/content/singleton/${isSeoPage ? "seopage" : "static"}?type=${encodeURIComponent(type)}`
      );
      if (res.item) {
        setForm({
          tenvi: String(res.item.tenvi || ""),
          motavi: String(res.item.motavi || ""),
          noidungvi: String(res.item.noidungvi || ""),
          photo: String(res.item.photo || ""),
          taptin: String(res.item.taptin || ""),
          hienthi: Number(res.item.hienthi ?? 1),
          titlevi: String(res.item.titlevi || ""),
          keywordsvi: String(res.item.keywordsvi || ""),
          descriptionvi: String(res.item.descriptionvi || ""),
        });
      } else {
        setForm({
          tenvi: "",
          motavi: "",
          noidungvi: "",
          photo: "",
          taptin: "",
          hienthi: 1,
          titlevi: "",
          keywordsvi: "",
          descriptionvi: "",
        });
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được dữ liệu trang");
    } finally {
      setLoading(false);
    }
  }, [isSeoPage, type, toast]);

  useEffect(() => {
    void loadData();
  }, [loadData]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      if (isSeoPage) {
        await apiFetch(
          `/api/content/singleton/seopage?type=${encodeURIComponent(type)}`,
          {
            method: "PUT",
            json: {
              data: {
                titlevi: String(form.titlevi || ""),
                keywordsvi: String(form.keywordsvi || ""),
                descriptionvi: String(form.descriptionvi || ""),
                photo: String(form.photo || ""),
              },
            },
          }
        );
      } else {
        const data: Record<string, unknown> = {
          hienthi: Number(form.hienthi ?? 1) ? 1 : 0,
        };
        if (staticCfg?.tieude !== false) data.tenvi = String(form.tenvi || "");
        if (staticCfg?.mota) data.motavi = String(form.motavi || "");
        if (staticCfg?.noidung) data.noidungvi = String(form.noidungvi || "");
        if (staticCfg?.images) data.photo = String(form.photo || "");
        if (staticCfg?.file) data.taptin = String(form.taptin || "");

        const seoPayload = staticCfg?.seo
          ? {
              titlevi: String(form.titlevi || form.tenvi || ""),
              keywordsvi: String(form.keywordsvi || ""),
              descriptionvi: String(form.descriptionvi || ""),
            }
          : {};

        await apiFetch(
          `/api/content/singleton/static?type=${encodeURIComponent(type)}`,
          {
            method: "PUT",
            json: { data, seo: seoPayload },
          }
        );
      }
      toast.success("Đã lưu thay đổi thành công");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu dữ liệu thất bại");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="py-20 flex justify-center">
        <Loader2 className="w-7 h-7 animate-spin text-[#1267CC]" />
      </div>
    );
  }

  return (
    <form onSubmit={handleSave} className="space-y-6 max-w-5xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC]">
            {isSeoPage ? "Cấu hình SEO Trang tĩnh" : "Quản lý Trang tĩnh"} • {type}
          </p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">{pageTitle}</h1>
        </div>
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 text-xs sm:text-sm font-bold text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
        >
          {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
          Lưu cấu hình
        </button>
      </div>

      {isSeoPage ? (
        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-5">
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
            <p className="text-[11px] uppercase font-bold text-slate-400 mb-1 flex items-center gap-1.5">
              <Globe className="w-3.5 h-3.5 text-[#1267CC]" /> Xem trước hiển thị trên Google
            </p>
            <p className="text-base font-semibold text-[#1a0dab] truncate">
              {String(form.titlevi || pageTitle)}
            </p>
            <p className="text-xs text-emerald-700">https://titkul.vn/{type}</p>
            <p className="text-xs text-slate-600 line-clamp-2 mt-1">
              {String(form.descriptionvi || "Chưa nhập mô tả SEO cho chuyên mục này...")}
            </p>
          </div>

          <MediaUploadField
            bucket={seopageCfg?.bucket || "seopage"}
            value={String(form.photo || "")}
            onChange={(fn) => setForm((p) => ({ ...p, photo: fn }))}
            label="Ảnh chia sẻ Mạng xã hội (OG Image)"
            hint={
              seopageCfg ? `${seopageCfg.width}×${seopageCfg.height}px` : "300×200px"
            }
          />

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              SEO Title
            </label>
            <input
              type="text"
              value={String(form.titlevi || "")}
              onChange={(e) => setForm((p) => ({ ...p, titlevi: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              SEO Keywords
            </label>
            <input
              type="text"
              value={String(form.keywordsvi || "")}
              onChange={(e) => setForm((p) => ({ ...p, keywordsvi: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              SEO Description
            </label>
            <textarea
              rows={3}
              value={String(form.descriptionvi || "")}
              onChange={(e) => setForm((p) => ({ ...p, descriptionvi: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 p-3 text-xs"
            />
          </div>
        </div>
      ) : (
        <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-5">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <span className="text-sm font-bold text-slate-900">Nội dung trang tĩnh</span>
            <div className="flex items-center gap-2">
              <span className="text-xs font-semibold text-slate-600">Hiển thị</span>
              <Switch
                checked={Number(form.hienthi ?? 1) > 0}
                onChange={(n) => setForm((p) => ({ ...p, hienthi: n ? 1 : 0 }))}
              />
            </div>
          </div>

          {Boolean(staticCfg?.images) && (
            <MediaUploadField
              bucket={String(staticCfg?.bucket || "news")}
              value={String(form.photo || "")}
              onChange={(fn) => setForm((p) => ({ ...p, photo: fn }))}
              label="Hình ảnh minh họa"
            />
          )}

          {Boolean(staticCfg?.file) && (
            <MediaUploadField
              bucket={String(staticCfg?.file_bucket || "file")}
              value={String(form.taptin || "")}
              onChange={(fn) => setForm((p) => ({ ...p, taptin: fn }))}
              label="Tệp tài liệu đính kèm"
              accept=".pdf,.doc,.docx,.xls,.xlsx,.ppt,.pptx,.zip,.rar"
            />
          )}

          {staticCfg?.tieude !== false && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Tiêu đề hiển thị
              </label>
              <input
                type="text"
                value={String(form.tenvi || "")}
                onChange={(e) => setForm((p) => ({ ...p, tenvi: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-medium"
              />
            </div>
          )}

          {Boolean(staticCfg?.mota) &&
            (staticCfg?.mota_cke ? (
              <RichTextEditor
                label="Mô tả ngắn / Lời dẫn"
                value={String(form.motavi || "")}
                onChange={(html) => setForm((p) => ({ ...p, motavi: html }))}
                defaultKeyword={String(form.tenvi || pageTitle)}
                aiSection="mota"
                minHeight="160px"
              />
            ) : (
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">Mô tả</label>
                <textarea
                  rows={4}
                  value={String(form.motavi || "")}
                  onChange={(e) => setForm((p) => ({ ...p, motavi: e.target.value }))}
                  className="w-full rounded-xl border border-slate-300 p-3 text-xs"
                />
              </div>
            ))}

          {Boolean(staticCfg?.noidung) && (
            <RichTextEditor
              label="Nội dung chi tiết"
              value={String(form.noidungvi || "")}
              onChange={(html) => setForm((p) => ({ ...p, noidungvi: html }))}
              defaultKeyword={String(form.tenvi || pageTitle)}
              aiSection="noidung"
              minHeight="520px"
              bucket="news"
            />
          )}
        </div>
      )}
    </form>
  );
}

/* ============================================================================
 * 2. STATIC PHOTO PAGE (Logo, Favicon, Banner, Popup, Watermark shortcut)
 * ========================================================================== */
export function PhotoStaticPage() {
  const { type = "logo" } = useParams<{ type: string }>();
  const { config, toast } = useApp();
  const cfg = config?.modules?.photo_static?.[type] || {};
  const titleMain = String(cfg.title_main || type);
  const isWatermark = Boolean(cfg.watermark) || type.startsWith("watermark");

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    photo: "",
    tenvi: "",
    link: "",
    motavi: "",
    hienthi: 1,
  });

  useEffect(() => {
    setLoading(true);
    apiFetch<{ item: Record<string, unknown> | null }>(
      `/api/photos/static/${encodeURIComponent(type)}`
    )
      .then((res) => {
        const it = res.item || {};
        setForm({
          photo: String(it.photo || ""),
          tenvi: String(it.tenvi || ""),
          link: String(it.link || ""),
          motavi: String(it.motavi || ""),
          hienthi: Number(it.hienthi ?? 1),
        });
      })
      .catch((err) =>
        toast.error(err instanceof Error ? err.message : "Không tải được hình ảnh tĩnh")
      )
      .finally(() => setLoading(false));
  }, [type, toast]);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const data: Record<string, unknown> = {
        photo: form.photo,
        hienthi: form.hienthi ? 1 : 0,
      };
      if (cfg.tieude) data.tenvi = form.tenvi;
      if (cfg.link) data.link = form.link;
      if (cfg.mota) data.motavi = form.motavi;

      await apiFetch(`/api/photos/static/${encodeURIComponent(type)}`, {
        method: "PUT",
        json: { data },
      });
      toast.success("Đã cập nhật hình ảnh thành công");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu hình ảnh thất bại");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="py-20 flex justify-center">
        <Loader2 className="w-7 h-7 animate-spin text-[#1267CC]" />
      </div>
    );
  }

  return (
    <form onSubmit={handleSave} className="space-y-6 max-w-3xl">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC]">Hình ảnh tĩnh • {type}</p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">{titleMain}</h1>
        </div>
        <div className="flex items-center gap-2">
          {isWatermark && (
            <Link
              to="/media?tab=watermark"
              className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-blue-50 px-3.5 py-2 text-xs font-bold text-[#1267CC] hover:bg-blue-100"
            >
              <Stamp className="w-4 h-4" /> Mở Studio Đóng dấu Watermark
            </Link>
          )}
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 text-xs sm:text-sm font-bold text-white hover:bg-blue-700 disabled:opacity-50"
          >
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            Lưu hình ảnh
          </button>
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-5">
        <div className="flex items-center justify-between pb-3 border-b border-slate-100">
          <span className="text-sm font-bold text-slate-900">Tệp & Thuộc tính hiển thị</span>
          <div className="flex items-center gap-2">
            <span className="text-xs font-semibold text-slate-600">Kích hoạt</span>
            <Switch
              checked={form.hienthi > 0}
              onChange={(n) => setForm((p) => ({ ...p, hienthi: n ? 1 : 0 }))}
            />
          </div>
        </div>

        <MediaUploadField
          bucket="photo"
          value={form.photo}
          onChange={(fn) => setForm((p) => ({ ...p, photo: fn }))}
          label={titleMain}
          hint={
            cfg.width && cfg.height ? `Kích thước chuẩn: ${cfg.width}×${cfg.height}px` : undefined
          }
        />

        {Boolean(cfg.tieude) && (
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Tiêu đề</label>
            <input
              type="text"
              value={form.tenvi}
              onChange={(e) => setForm((p) => ({ ...p, tenvi: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
            />
          </div>
        )}

        {Boolean(cfg.link) && (
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Liên kết đích (URL khi nhấp vào ảnh)
            </label>
            <input
              type="text"
              value={form.link}
              onChange={(e) => setForm((p) => ({ ...p, link: e.target.value }))}
              placeholder="https://..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
            />
          </div>
        )}

        {Boolean(cfg.mota) && (
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Mô tả</label>
            <textarea
              rows={3}
              value={form.motavi}
              onChange={(e) => setForm((p) => ({ ...p, motavi: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 p-3 text-xs"
            />
          </div>
        )}
      </div>
    </form>
  );
}

/* ============================================================================
 * 3. MULTI PHOTO PAGE (Sliders, Partners, Social Icons, Product Feature Cards)
 * ========================================================================== */
export function PhotoMultiPage() {
  const { type = "slider" } = useParams<{ type: string }>();
  const { config, toast, confirmAction } = useApp();
  const cfg = config?.modules?.photo_multi?.[type] || {};
  const titleMain = String(cfg.title_main_photo || type);
  const selectMap = (cfg.select_photo as Record<string, string> | undefined) || undefined;

  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    photo: "",
    tenvi: "",
    link: "",
    link_video: "",
    motavi: "",
    selectTag: "",
    stt: 1,
    hienthi: 1,
  });

  const parseRowSelect = (row: Record<string, unknown>): string => {
    const raw = row.options;
    if (!raw) return "";
    if (typeof raw === "object") {
      return String((raw as Record<string, unknown>).select || "");
    }
    if (typeof raw === "string") {
      try {
        const parsed = JSON.parse(raw) as Record<string, unknown>;
        return String(parsed.select || "");
      } catch {
        return "";
      }
    }
    return "";
  };

  const loadPhotos = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{
        items: Array<Record<string, unknown>>;
        total: number;
      }>(`/api/photos?type=${encodeURIComponent(type)}&page=${page}&page_size=24`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được danh sách hình ảnh");
    } finally {
      setLoading(false);
    }
  }, [type, page, toast]);

  useEffect(() => {
    setPage(1);
  }, [type]);

  useEffect(() => {
    void loadPhotos();
  }, [loadPhotos]);

  const openModal = (row?: Record<string, unknown>) => {
    if (!row) {
      setEditingId(null);
      setForm({
        photo: "",
        tenvi: "",
        link: "",
        link_video: "",
        motavi: "",
        selectTag: selectMap ? Object.keys(selectMap)[0] || "" : "",
        stt: items.length + 1,
        hienthi: 1,
      });
    } else {
      setEditingId(Number(row.id));
      setForm({
        photo: String(row.photo || ""),
        tenvi: String(row.tenvi || ""),
        link: String(row.link || ""),
        link_video: String(row.link_video || ""),
        motavi: String(row.motavi || ""),
        selectTag: parseRowSelect(row),
        stt: Number(row.stt || 1),
        hienthi: Number(row.hienthi ?? 1),
      });
    }
    setModalOpen(true);
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaving(true);
    try {
      const data: Record<string, unknown> = {
        stt: form.stt,
        hienthi: form.hienthi ? 1 : 0,
      };
      if (cfg.images_photo !== false) data.photo = form.photo;
      if (cfg.tieude_photo) data.tenvi = form.tenvi;
      if (cfg.link_photo) data.link = form.link;
      if (cfg.video_photo) data.link_video = form.link_video;
      if (cfg.mota_photo) data.motavi = form.motavi;
      if (selectMap) {
        data.options = JSON.stringify({ select: form.selectTag });
      }

      if (editingId) {
        await apiFetch(`/api/photos/${editingId}?type=${encodeURIComponent(type)}`, {
          method: "PATCH",
          json: { data },
        });
        toast.success("Đã cập nhật mục hình ảnh");
      } else {
        await apiFetch(`/api/photos?type=${encodeURIComponent(type)}`, {
          method: "POST",
          json: { data },
        });
        toast.success("Đã thêm hình ảnh mới");
      }
      setModalOpen(false);
      void loadPhotos();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu thất bại");
    } finally {
      setSaving(false);
    }
  };

  const handleToggle = async (id: number) => {
    try {
      const res = await apiFetch<{ value: number }>("/api/admin/status", {
        method: "POST",
        json: { resource: "photo", id, field: "hienthi", type },
      });
      setItems((prev) =>
        prev.map((r) => (Number(r.id) === id ? { ...r, hienthi: res.value } : r))
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đổi được trạng thái");
    }
  };

  const handleDelete = async (id: number) => {
    const ok = await confirmAction({
      title: "Xóa mục hình ảnh",
      description: "Bạn có chắc muốn xóa mục này khỏi danh sách hiển thị?",
      confirmLabel: "Xóa",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/photos/${id}?type=${encodeURIComponent(type)}`, {
        method: "DELETE",
      });
      toast.success("Đã xóa mục hình ảnh");
      void loadPhotos();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xóa thất bại");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC]">Danh sách Hình ảnh & Liên kết • {type}</p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">{titleMain}</h1>
        </div>
        <button
          type="button"
          onClick={() => openModal()}
          className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs hover:bg-blue-700"
        >
          <Plus className="w-4 h-4" /> Thêm mới
        </button>
      </div>

      {loading ? (
        <div className="py-16 flex justify-center">
          <Loader2 className="w-7 h-7 animate-spin text-[#1267CC]" />
        </div>
      ) : items.length === 0 ? (
        <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-xs text-slate-400">
          Chưa có mục nào trong danh sách {titleMain}.
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
          {items.map((row) => {
            const id = Number(row.id);
            const photo = String(row.photo || "");
            const tagKey = selectMap ? parseRowSelect(row) : "";
            return (
              <div
                key={id}
                className="group rounded-2xl border border-slate-200/80 bg-white shadow-xs overflow-hidden flex flex-col"
              >
                {cfg.images_photo !== false && (
                  <div className="h-40 w-full bg-slate-100 overflow-hidden relative">
                    <AuthenticatedImage
                      bucket="photo"
                      filename={photo}
                      spec="400x260x2"
                      className="h-full w-full object-contain p-2"
                    />
                    <span className="absolute top-2.5 left-2.5 rounded-md bg-slate-900/75 px-2 py-0.5 text-[10px] font-bold text-white">
                      STT #{Number(row.stt || 1)}
                    </span>
                  </div>
                )}
                <div className="p-4 flex-1 flex flex-col justify-between space-y-3">
                  <div>
                    {tagKey && selectMap && (
                      <div className="mb-1.5">
                        <Badge tone="blue">{selectMap[tagKey] || tagKey}</Badge>
                      </div>
                    )}
                    <h3 className="text-sm font-bold text-slate-900 line-clamp-2">
                      {String(row.tenvi || row.link || `Mục #${id}`)}
                    </h3>
                    {row.motavi ? (
                      <p className="mt-1 text-xs text-slate-500 line-clamp-2">
                        {String(row.motavi)}
                      </p>
                    ) : null}
                    {row.link ? (
                      <a
                        href={String(row.link)}
                        target="_blank"
                        rel="noreferrer"
                        className="mt-1.5 inline-flex items-center gap-1 text-[11px] text-[#1267CC] hover:underline truncate max-w-full"
                      >
                        <ExternalLink className="w-3 h-3 shrink-0" />
                        <span className="truncate">{String(row.link)}</span>
                      </a>
                    ) : null}
                  </div>

                  <div className="flex items-center justify-between pt-2 border-t border-slate-100">
                    <div className="flex items-center gap-2">
                      <Switch
                        checked={Number(row.hienthi ?? 1) > 0}
                        onChange={() => void handleToggle(id)}
                      />
                      <span className="text-[11px] text-slate-500">Hiển thị</span>
                    </div>
                    <div className="flex items-center gap-1">
                      <button
                        type="button"
                        onClick={() => openModal(row)}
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
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}

      {total > 24 && (
        <div className="rounded-2xl border border-slate-200 bg-white">
          <Pagination page={page} pageSize={24} total={total} onPageChange={setPage} />
        </div>
      )}

      <Modal
        open={modalOpen}
        onClose={() => setModalOpen(false)}
        title={editingId ? `Chỉnh sửa #${editingId}` : `Thêm ${titleMain}`}
      >
        <form onSubmit={handleSave} className="space-y-4">
          {cfg.images_photo !== false && (
            <MediaUploadField
              bucket="photo"
              value={form.photo}
              onChange={(fn) => setForm((p) => ({ ...p, photo: fn }))}
              label="Hình ảnh"
              hint={
                cfg.width_photo && cfg.height_photo
                  ? `${cfg.width_photo}×${cfg.height_photo}px`
                  : undefined
              }
            />
          )}

          {selectMap && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Thuộc giải pháp / sản phẩm
              </label>
              <select
                value={form.selectTag}
                onChange={(e) => setForm((p) => ({ ...p, selectTag: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-medium"
              >
                {Object.entries(selectMap).map(([val, label]) => (
                  <option key={val} value={val}>
                    {label}
                  </option>
                ))}
              </select>
            </div>
          )}

          {Boolean(cfg.tieude_photo) && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Tiêu đề</label>
              <input
                type="text"
                value={form.tenvi}
                onChange={(e) => setForm((p) => ({ ...p, tenvi: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
              />
            </div>
          )}

          {Boolean(cfg.link_photo) && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Liên kết URL</label>
              <input
                type="text"
                value={form.link}
                onChange={(e) => setForm((p) => ({ ...p, link: e.target.value }))}
                placeholder="https://..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
              />
            </div>
          )}

          {Boolean(cfg.video_photo) && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Link Video YouTube
              </label>
              <input
                type="text"
                value={form.link_video}
                onChange={(e) => setForm((p) => ({ ...p, link_video: e.target.value }))}
                placeholder="https://www.youtube.com/watch?v=..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
              />
            </div>
          )}

          {Boolean(cfg.mota_photo) && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Mô tả</label>
              <textarea
                rows={3}
                value={form.motavi}
                onChange={(e) => setForm((p) => ({ ...p, motavi: e.target.value }))}
                className="w-full rounded-xl border border-slate-300 p-3 text-xs"
              />
            </div>
          )}

          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">STT</label>
              <input
                type="number"
                value={form.stt}
                onChange={(e) => setForm((p) => ({ ...p, stt: Number(e.target.value || 1) }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
              />
            </div>
            <div className="flex items-center justify-between pt-5">
              <span className="text-xs font-bold text-slate-700">Hiển thị</span>
              <Switch
                checked={form.hienthi > 0}
                onChange={(n) => setForm((p) => ({ ...p, hienthi: n ? 1 : 0 }))}
              />
            </div>
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setModalOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {saving && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Lưu lại
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

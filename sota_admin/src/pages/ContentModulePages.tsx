import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  apiFetch,
  downloadAuthenticatedFile,
  formatCurrencyVND,
  formatUnixTime,
  vietnameseSlug,
} from "../lib/api";
import type { ContentTypeConfig, GallerySubConfig } from "../lib/types";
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
  Plus,
  Search,
  Trash2,
  Edit3,
  Copy,
  FileSpreadsheet,
  Upload,
  ArrowLeft,
  Save,
  CheckCircle2,
  AlertTriangle,
  Loader2,
  Globe,
  Images,
  Star,
  FolderTree,
} from "lucide-react";

interface CategoryOption {
  id: number;
  label: string;
}

function makeDraftHash(): string {
  const arr = new Uint8Array(8);
  crypto.getRandomValues(arr);
  return (
    "d_" +
    Array.from(arr)
      .map((b) => b.toString(16).padStart(2, "0"))
      .join("")
  );
}

/* ----------------------------------------------------------------------------
 * Multi-site publishing (news / case study → website chính, Mầm non, Phổ thông)
 * -------------------------------------------------------------------------- */
const PUBLIC_SITE_SHORT_LABELS: Record<string, string> = {
  main: "Web chính",
  mamnon: "Mầm non",
  phothong: "Phổ thông",
};

function parsePublicSites(raw: unknown): string[] {
  const text = typeof raw === "string" ? raw : Array.isArray(raw) ? raw.join(",") : "";
  const seen = new Set<string>();
  for (const part of text.split(",")) {
    const code = part.trim().toLowerCase();
    if (code) seen.add(code);
  }
  // Rows created before the multi-site migration belong to the main site.
  if (raw === undefined || raw === null) seen.add("main");
  return Array.from(seen);
}

function PublicSitesPicker({
  sites,
  value,
  onChange,
}: {
  sites: Array<{ code: string; label: string }>;
  value: string[];
  onChange: (next: string[]) => void;
}) {
  const allCodes = sites.map((s) => s.code);
  const allChecked = allCodes.every((c) => value.includes(c));
  const toggle = (code: string) => {
    const next = value.includes(code) ? value.filter((c) => c !== code) : [...value, code];
    onChange(allCodes.filter((c) => next.includes(c)));
  };
  return (
    <div className="rounded-xl border border-slate-200 bg-slate-50/60 p-3 space-y-2">
      <div className="flex items-center justify-between">
        <span className="text-xs font-bold text-slate-800">Đăng lên website</span>
        <button
          type="button"
          onClick={() => onChange(allChecked ? [] : allCodes)}
          className="text-[11px] font-bold text-[#1267CC] hover:underline"
        >
          {allChecked ? "Bỏ chọn tất cả" : `Chọn cả ${allCodes.length} web`}
        </button>
      </div>
      {sites.map((s) => (
        <label key={s.code} className="flex items-center gap-2 text-xs font-medium text-slate-700 cursor-pointer">
          <input
            type="checkbox"
            checked={value.includes(s.code)}
            onChange={() => toggle(s.code)}
            className="h-4 w-4 rounded border-slate-300 text-[#1267CC]"
          />
          {s.label}
        </label>
      ))}
      {value.length === 0 && (
        <p className="text-[11px] font-semibold text-rose-600">Chọn ít nhất một website để đăng.</p>
      )}
    </div>
  );
}

function filterAllowedPublicSites(
  allSites: Array<{ code: string; label: string }> | undefined,
  allowed?: string[]
): Array<{ code: string; label: string }> {
  const list = allSites ?? [];
  if (!allowed || allowed.length === 0) return list;
  return list.filter((s) => allowed.includes(s.code));
}

function resolveContentApiBase(
  cleanRes: "product" | "news",
  typeCfg?: ContentTypeConfig
): { basePath: string; dedicated: boolean } {
  const defaultBase = `/api/content/${cleanRes}`;
  const custom = typeCfg?.api_base?.trim();
  if (custom && custom !== defaultBase) {
    return { basePath: custom, dedicated: true };
  }
  return { basePath: defaultBase, dedicated: false };
}

/* ============================================================================
 * 1. CONTENT LIST PAGE (Products & News/Articles)
 * ========================================================================== */
export function ContentListPage() {
  const { resource = "product", type = "san-pham" } = useParams<{
    resource: string;
    type: string;
  }>();
  const [searchParams, setSearchParams] = useSearchParams();
  const navigate = useNavigate();
  const { config, toast, confirmAction } = useApp();

  const cleanRes = resource === "product" ? "product" : "news";
  const typeCfg: ContentTypeConfig | undefined =
    config?.modules?.[cleanRes]?.[type];
  const { basePath: contentApiBase, dedicated: isDedicatedApi } =
    resolveContentApiBase(cleanRes, typeCfg);
  const selectableSites = filterAllowedPublicSites(
    config?.public_sites,
    typeCfg?.allowed_sites
  );

  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const pageSize = 20;
  const [keyword, setKeyword] = useState("");
  const [searchInput, setSearchInput] = useState("");
  const [idList, setIdList] = useState<number>(0);
  const [idCat, setIdCat] = useState<number>(0);
  const [hienthiFilter, setHienthiFilter] = useState<string>("");
  const [siteFilter, setSiteFilter] = useState<string>("");
  const [listOptions, setListOptions] = useState<CategoryOption[]>([]);
  const [catOptions, setCatOptions] = useState<CategoryOption[]>([]);
  const [selectedIds, setSelectedIds] = useState<number[]>([]);
  const [loading, setLoading] = useState(true);

  // Excel import modal
  const [importOpen, setImportOpen] = useState(false);
  const [importFile, setImportFile] = useState<File | null>(null);
  const [importDryRun, setImportDryRun] = useState(true);
  const [importing, setImporting] = useState(false);
  const [importResult, setImportResult] = useState<Record<string, unknown> | null>(null);

  useEffect(() => {
    setPage(1);
    setKeyword("");
    setSearchInput("");
    setIdList(0);
    setIdCat(0);
    setHienthiFilter("");
    setSiteFilter("");
    setSelectedIds([]);
  }, [cleanRes, type]);

  // Load level-1 categories if enabled
  useEffect(() => {
    if (!typeCfg?.list) {
      setListOptions([]);
      return;
    }
    apiFetch<{ items: Array<Record<string, unknown>> }>(
      `/api/catalog/${cleanRes}_list?type=${encodeURIComponent(type)}&page=1&page_size=100`
    )
      .then((res) =>
        setListOptions(
          (res.items || []).map((r) => ({
            id: Number(r.id),
            label: String(r.tenvi || `#${r.id}`),
          }))
        )
      )
      .catch(() => setListOptions([]));
  }, [cleanRes, type, typeCfg?.list]);

  // Load level-2 categories when idList changes
  useEffect(() => {
    if (!typeCfg?.cat || !idList) {
      setCatOptions([]);
      setIdCat(0);
      return;
    }
    apiFetch<{ items: CategoryOption[] }>(
      `/api/admin/categories?table=${cleanRes}_cat&level=0&parent_id=${idList}&type=${encodeURIComponent(type)}`
    )
      .then((res) => setCatOptions(res.items || []))
      .catch(() => setCatOptions([]));
  }, [cleanRes, type, typeCfg?.cat, idList]);

  const loadRecords = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({
        page: String(page),
        page_size: String(pageSize),
      });
      if (!isDedicatedApi) qs.set("type", type);
      if (keyword) qs.set("keyword", keyword);
      if (idList > 0) qs.set("id_list", String(idList));
      if (idCat > 0) qs.set("id_cat", String(idCat));
      if (hienthiFilter !== "") qs.set("hienthi", hienthiFilter);
      if (siteFilter && typeCfg?.sites) qs.set("site", siteFilter);

      const res = await apiFetch<{
        items: Array<Record<string, unknown>>;
        total: number;
      }>(`${contentApiBase}?${qs.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
      setSelectedIds([]);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được danh sách");
    } finally {
      setLoading(false);
    }
  }, [cleanRes, contentApiBase, isDedicatedApi, type, page, keyword, idList, idCat, hienthiFilter, siteFilter, typeCfg?.sites, toast]);

  useEffect(() => {
    void loadRecords();
  }, [loadRecords]);

  // Handle sidebar Excel shortcuts (?excel=product_import | product_export)
  useEffect(() => {
    const excelMode = searchParams.get("excel");
    if (!excelMode) return;
    if (excelMode === "product_import") {
      setImportOpen(true);
    } else if (excelMode === "product_export") {
      void downloadAuthenticatedFile(
        `/api/exports/products.xlsx?type=${encodeURIComponent(type)}`,
        `products-${type}.xlsx`
      ).catch((err) =>
        toast.error(err instanceof Error ? err.message : "Không xuất được tệp Excel")
      );
    }
    searchParams.delete("excel");
    setSearchParams(searchParams, { replace: true });
  }, [searchParams, setSearchParams, type, toast]);

  const handleToggleStatus = async (id: number, field: string) => {
    try {
      const res = await apiFetch<{ value: number }>("/api/admin/status", {
        method: "POST",
        json: { resource: cleanRes, id, field, type },
      });
      setItems((prev) =>
        prev.map((row) => (Number(row.id) === id ? { ...row, [field]: res.value } : row))
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không cập nhật được trạng thái");
    }
  };

  const handleUpdateStt = async (id: number, value: number) => {
    try {
      await apiFetch("/api/admin/stt", {
        method: "POST",
        json: { resource: cleanRes, id, value: Math.max(0, value), type },
      });
      setItems((prev) =>
        prev.map((row) => (Number(row.id) === id ? { ...row, stt: value } : row))
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không lưu được thứ tự");
    }
  };

  const handleCopy = async (id: number) => {
    try {
      const copyImg = Boolean(typeCfg?.copy_image);
      const copyQs = isDedicatedApi
        ? `copy_image=${copyImg}`
        : `type=${encodeURIComponent(type)}&copy_image=${copyImg}`;
      await apiFetch(`${contentApiBase}/${id}/copy?${copyQs}`, {
        method: "POST",
      });
      toast.success("Đã nhân bản bài viết thành công");
      void loadRecords();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không nhân bản được");
    }
  };

  const handleDeleteOne = async (id: number, name: string) => {
    const ok = await confirmAction({
      title: "Xóa nội dung",
      description: `Bạn có chắc muốn xóa "${name}"? Hệ thống sẽ tự động dọn SEO, album ảnh và tệp không còn tham chiếu.`,
      confirmLabel: "Xóa vĩnh viễn",
      danger: true,
    });
    if (!ok) return;
    try {
      const delUrl = isDedicatedApi
        ? `${contentApiBase}/${id}`
        : `${contentApiBase}/${id}?type=${encodeURIComponent(type)}`;
      await apiFetch(delUrl, {
        method: "DELETE",
      });
      toast.success("Đã xóa mục nội dung");
      void loadRecords();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xóa thất bại");
    }
  };

  const handleBulkDelete = async () => {
    if (selectedIds.length === 0) return;
    const ok = await confirmAction({
      title: `Xóa ${selectedIds.length} mục đã chọn`,
      description: "Thao tác này không thể hoàn tác. Dữ liệu SEO và gallery liên quan cũng sẽ được xóa.",
      confirmLabel: `Xóa ${selectedIds.length} mục`,
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(contentApiBase, {
        method: "DELETE",
        json: isDedicatedApi ? { ids: selectedIds } : { type, ids: selectedIds },
      });
      toast.success(`Đã xóa ${selectedIds.length} mục`);
      void loadRecords();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xóa hàng loạt thất bại");
    }
  };

  const handleRunImport = async () => {
    if (!importFile) {
      toast.error("Vui lòng chọn tệp Excel (.xlsx hoặc .xls)");
      return;
    }
    setImporting(true);
    setImportResult(null);
    try {
      const form = new FormData();
      form.append("file", importFile);
      const res = await apiFetch<Record<string, unknown>>(
        `/api/import/products.xlsx?type=${encodeURIComponent(type)}&dry_run=${importDryRun}`,
        { method: "POST", body: form }
      );
      setImportResult(res);
      if (!importDryRun) {
        toast.success("Đã nhập dữ liệu sản phẩm từ Excel thành công");
        void loadRecords();
      } else {
        toast.info("Đã kiểm tra thử (Dry-run) tệp Excel hợp lệ");
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Nhập Excel thất bại");
    } finally {
      setImporting(false);
    }
  };

  const checkEntries = Object.entries(typeCfg?.check || {}).filter(
    ([k]) => k === "noibat"
  );
  const bucket = typeCfg?.bucket || cleanRes;

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold text-[#1267CC]">
            <span>{cleanRes === "product" ? "Quản lý Sản phẩm" : "Quản lý Nội dung"}</span>
            <span>•</span>
            <span className="font-mono text-slate-400">{type}</span>
          </div>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">
            {typeCfg?.title_main || type}
          </h1>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {cleanRes === "product" && config?.runtime_flags?.product_export_enabled && (
            <button
              type="button"
              onClick={() =>
                void downloadAuthenticatedFile(
                  `/api/exports/products.xlsx?type=${encodeURIComponent(type)}`,
                  `products-${type}.xlsx`
                ).catch((err) =>
                  toast.error(err instanceof Error ? err.message : "Không xuất được Excel")
                )
              }
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <FileSpreadsheet className="w-4 h-4 text-emerald-600" /> Xuất Excel
            </button>
          )}

          {cleanRes === "product" && (
            <button
              type="button"
              onClick={() => {
                setImportResult(null);
                setImportOpen(true);
              }}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Upload className="w-4 h-4 text-[#1267CC]" /> Nhập Excel
            </button>
          )}

          {selectedIds.length > 0 && (
            <button
              type="button"
              onClick={() => void handleBulkDelete()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-rose-50 border border-rose-200 px-3.5 py-2 text-xs font-bold text-rose-700 hover:bg-rose-100"
            >
              <Trash2 className="w-4 h-4" /> Xóa ({selectedIds.length})
            </button>
          )}

          <Link
            to={`/content/${cleanRes}/${type}/new`}
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs sm:text-sm font-bold text-white shadow-xs hover:bg-blue-700"
          >
            <Plus className="w-4 h-4" /> Thêm mới
          </Link>
        </div>
      </div>

      {/* Category Quick Links + Filters */}
      <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs space-y-3">
        {(typeCfg?.list || typeCfg?.cat) && (
          <div className="flex flex-wrap items-center gap-2 pb-3 border-b border-slate-100 text-xs">
            <span className="text-slate-500 font-medium flex items-center gap-1">
              <FolderTree className="w-3.5 h-3.5 text-[#1267CC]" /> Danh mục phân cấp:
            </span>
            {typeCfg?.list && (
              <Link
                to={`/catalog/${cleanRes}_list/${type}`}
                className="rounded-lg bg-slate-100 px-2.5 py-1 font-semibold text-slate-700 hover:bg-blue-50 hover:text-[#1267CC]"
              >
                {typeCfg.title_main_list || "Danh mục cấp 1"}
              </Link>
            )}
            {typeCfg?.cat && (
              <Link
                to={`/catalog/${cleanRes}_cat/${type}`}
                className="rounded-lg bg-slate-100 px-2.5 py-1 font-semibold text-slate-700 hover:bg-blue-50 hover:text-[#1267CC]"
              >
                {typeCfg.title_main_cat || "Danh mục cấp 2"}
              </Link>
            )}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setPage(1);
              setKeyword(searchInput.trim());
            }}
            className="flex-1 min-w-[220px] relative"
          >
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              placeholder="Tìm theo tiêu đề, đường dẫn slug hoặc mã SP..."
              className="w-full rounded-xl border border-slate-200 bg-slate-50/70 pl-9 pr-20 py-2 text-xs text-slate-800 focus:border-[#1267CC] focus:bg-white focus:outline-none"
            />
            <button
              type="submit"
              className="absolute right-1.5 top-1/2 -translate-y-1/2 rounded-lg bg-[#1267CC] px-2.5 py-1 text-[11px] font-semibold text-white"
            >
              Tìm
            </button>
          </form>

          {typeCfg?.list && (
            <select
              value={idList}
              onChange={(e) => {
                setIdList(Number(e.target.value));
                setPage(1);
              }}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700"
            >
              <option value={0}>Tất cả danh mục cấp 1</option>
              {listOptions.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>
          )}

          {typeCfg?.cat && idList > 0 && (
            <select
              value={idCat}
              onChange={(e) => {
                setIdCat(Number(e.target.value));
                setPage(1);
              }}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700"
            >
              <option value={0}>Tất cả danh mục cấp 2</option>
              {catOptions.map((opt) => (
                <option key={opt.id} value={opt.id}>
                  {opt.label}
                </option>
              ))}
            </select>
          )}

          <select
            value={hienthiFilter}
            onChange={(e) => {
              setHienthiFilter(e.target.value);
              setPage(1);
            }}
            className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700"
          >
            <option value="">Tất cả trạng thái</option>
            <option value="1">Đang hiển thị</option>
            <option value="0">Đang ẩn</option>
          </select>

          {typeCfg?.sites && selectableSites.length > 0 && (
            <select
              value={siteFilter}
              onChange={(e) => {
                setSiteFilter(e.target.value);
                setPage(1);
              }}
              className="rounded-xl border border-slate-200 bg-white px-3 py-2 text-xs font-medium text-slate-700"
            >
              <option value="">Tất cả website</option>
              {selectableSites.map((s) => (
                <option key={s.code} value={s.code}>
                  {s.label}
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {/* Data Table */}
      <div className="rounded-2xl border border-slate-200/80 bg-white shadow-xs overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left border-collapse">
            <thead>
              <tr className="border-b border-slate-100 bg-slate-50/80 text-[11px] font-bold uppercase tracking-wider text-slate-500">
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
                <th className="py-3.5 px-2 w-16">STT</th>
                {typeCfg?.images !== false && <th className="py-3.5 px-3 w-20">Hình</th>}
                <th className="py-3.5 px-3">Tiêu đề</th>
                {typeCfg?.gia && <th className="py-3.5 px-3">Giá bán</th>}
                {checkEntries.map(([key, label]) => (
                  <th key={key} className="py-3.5 px-3 text-center">
                    {label}
                  </th>
                ))}
                <th className="py-3.5 px-3 text-center">Hiển thị</th>
                <th className="py-3.5 pl-3 pr-5 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-sm">
              {loading ? (
                <tr>
                  <td colSpan={9} className="py-14 text-center text-slate-400">
                    <Loader2 className="w-6 h-6 animate-spin mx-auto mb-2 text-[#1267CC]" />
                    <span className="text-xs">Đang tải dữ liệu...</span>
                  </td>
                </tr>
              ) : items.length === 0 ? (
                <tr>
                  <td colSpan={9} className="py-14 text-center text-xs text-slate-400">
                    Chưa có bản ghi nào phù hợp bộ lọc.
                  </td>
                </tr>
              ) : (
                items.map((row) => {
                  const id = Number(row.id);
                  const checked = selectedIds.includes(id);
                  const photo = String(row.photo || "");
                  return (
                    <tr key={id} className="hover:bg-slate-50/70 transition">
                      <td className="py-3 pl-4 pr-2">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={(e) =>
                            setSelectedIds((prev) =>
                              e.target.checked
                                ? [...prev, id]
                                : prev.filter((item) => item !== id)
                            )
                          }
                          className="rounded border-slate-300"
                        />
                      </td>
                      <td className="py-3 px-2">
                        <input
                          type="number"
                          defaultValue={Number(row.stt || 0)}
                          onBlur={(e) => {
                            const nextVal = Number(e.target.value || 0);
                            if (nextVal !== Number(row.stt || 0)) {
                              void handleUpdateStt(id, nextVal);
                            }
                          }}
                          className="w-14 rounded-lg border border-slate-200 px-2 py-1 text-center text-xs font-semibold text-slate-700 focus:border-[#1267CC] focus:outline-none"
                        />
                      </td>
                      {typeCfg?.images !== false && (
                        <td className="py-3 px-3">
                          <div className="h-12 w-16 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
                            {photo ? (
                              <AuthenticatedImage
                                bucket={bucket}
                                filename={photo}
                                spec="160x120x1"
                                className="h-full w-full object-cover"
                              />
                            ) : (
                              <div className="h-full w-full flex items-center justify-center text-[10px] text-slate-400">
                                No img
                              </div>
                            )}
                          </div>
                        </td>
                      )}
                      <td className="py-3 px-3 max-w-md">
                        <button
                          type="button"
                          onClick={() => navigate(`/content/${cleanRes}/${type}/${id}`)}
                          className="text-left font-bold text-slate-900 hover:text-[#1267CC] line-clamp-2"
                        >
                          {String(row.tenvi || `(Chưa đặt tiêu đề #${id})`)}
                        </button>
                        <div className="mt-0.5 flex flex-wrap items-center gap-2 text-[11px] text-slate-400">
                          {row.masp ? <Badge tone="blue">Mã: {String(row.masp)}</Badge> : null}
                          {row.tenkhongdauvi ? (
                            <span className="font-mono truncate max-w-xs">
                              /{String(row.tenkhongdauvi)}
                            </span>
                          ) : null}
                          {row.ngaytao ? (
                            <span>• {formatUnixTime(row.ngaytao as number)}</span>
                          ) : null}
                          {typeCfg?.sites
                            ? parsePublicSites(row.sites).map((code) => (
                                <Badge key={code} tone={code === "main" ? "blue" : code === "mamnon" ? "amber" : "green"}>
                                  {PUBLIC_SITE_SHORT_LABELS[code] ?? code}
                                </Badge>
                              ))
                            : null}
                        </div>
                      </td>
                      {typeCfg?.gia && (
                        <td className="py-3 px-3 whitespace-nowrap text-xs">
                          <div className="font-bold text-slate-900">
                            {formatCurrencyVND((row.giamoi || row.gia) as number)}
                          </div>
                          {Number(row.giamoi || 0) > 0 && Number(row.gia || 0) > 0 && (
                            <div className="text-[11px] text-slate-400 line-through">
                              {formatCurrencyVND(row.gia as number)}
                            </div>
                          )}
                        </td>
                      )}
                      {checkEntries.map(([key]) => (
                        <td key={key} className="py-3 px-3 text-center">
                          <Switch
                            checked={Number(row[key] || 0) > 0}
                            onChange={() => void handleToggleStatus(id, key)}
                          />
                        </td>
                      ))}
                      <td className="py-3 px-3 text-center">
                        <Switch
                          checked={Number(row.hienthi ?? 1) > 0}
                          onChange={() => void handleToggleStatus(id, "hienthi")}
                        />
                      </td>
                      <td className="py-3 pl-3 pr-5 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-1">
                          {typeCfg?.copy && (
                            <button
                              type="button"
                              title="Nhân bản"
                              onClick={() => void handleCopy(id)}
                              className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-800"
                            >
                              <Copy className="w-4 h-4" />
                            </button>
                          )}
                          <Link
                            to={`/content/${cleanRes}/${type}/${id}`}
                            title="Chỉnh sửa"
                            className="rounded-lg p-1.5 text-[#1267CC] hover:bg-blue-50"
                          >
                            <Edit3 className="w-4 h-4" />
                          </Link>
                          <button
                            type="button"
                            title="Xóa"
                            onClick={() =>
                              void handleDeleteOne(id, String(row.tenvi || `#${id}`))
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

        <Pagination page={page} pageSize={pageSize} total={total} onPageChange={setPage} />
      </div>

      {/* Excel Import Modal */}
      <Modal
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Nhập danh sách sản phẩm từ Excel"
        subtitle="Hỗ trợ kiểm tra thử (Dry-run) 11 cột chuẩn Sota trước khi ghi vào cơ sở dữ liệu"
      >
        <div className="space-y-4">
          {!config?.runtime_flags?.product_import_enabled && (
            <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              Cờ <code>SOTA_PRODUCT_IMPORT_ENABLED</code> hiện đang tắt cho ghi thật; bạn vẫn có thể
              chạy chế độ <strong>Kiểm tra thử (Dry-run)</strong> để xác thực cấu trúc tệp Excel.
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1.5">
              Chọn tệp Excel (.xlsx hoặc .xls)
            </label>
            <input
              type="file"
              accept=".xlsx,.xls"
              onChange={(e) => setImportFile(e.target.files?.[0] || null)}
              className="w-full rounded-xl border border-slate-300 p-2.5 text-xs"
            />
          </div>

          <label className="flex items-center gap-2.5 text-xs font-semibold text-slate-700">
            <input
              type="checkbox"
              checked={importDryRun}
              onChange={(e) => setImportDryRun(e.target.checked)}
              className="rounded border-slate-300"
            />
            Chế độ kiểm tra thử (Dry-run — không ghi đè DB)
          </label>

          {importResult && (
            <div className="rounded-xl border border-emerald-200 bg-emerald-50 p-3.5 text-xs text-emerald-950 space-y-1">
              <p className="font-bold">Kết quả xử lý tệp Excel:</p>
              <pre className="text-[11px] font-mono whitespace-pre-wrap">
                {JSON.stringify(importResult, null, 2)}
              </pre>
            </div>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setImportOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Đóng
            </button>
            <button
              type="button"
              disabled={importing || !importFile}
              onClick={() => void handleRunImport()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {importing && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              {importDryRun ? "Kiểm tra tệp (Dry-run)" : "Thực hiện Nhập dữ liệu"}
            </button>
          </div>
        </div>
      </Modal>
    </div>
  );
}

/* ============================================================================
 * 2. CONTENT EDITOR PAGE (Create / Edit Product or News + Galleries + SEO + AI)
 * ========================================================================== */
export function ContentEditorPage() {
  const { resource = "product", type = "san-pham", id } = useParams<{
    resource: string;
    type: string;
    id?: string;
  }>();
  const cleanRes = resource === "product" ? "product" : "news";
  return <ContentEditorPageInner key={`${cleanRes}:${type}:${id || "new"}`} />;
}

function ContentEditorPageInner() {
  const { resource = "product", type = "san-pham", id } = useParams<{
    resource: string;
    type: string;
    id?: string;
  }>();
  const navigate = useNavigate();
  const { config, toast } = useApp();

  const cleanRes = resource === "product" ? "product" : "news";
  const isNew = !id || id === "new";
  const recordId = !isNew ? Number(id) : 0;
  const typeCfg: ContentTypeConfig | undefined =
    config?.modules?.[cleanRes]?.[type];
  const bucket = typeCfg?.bucket || cleanRes;
  const { basePath: contentApiBase, dedicated: isDedicatedApi } =
    resolveContentApiBase(cleanRes, typeCfg);
  const selectableSites = filterAllowedPublicSites(
    config?.public_sites,
    typeCfg?.allowed_sites
  );

  const [draftHash] = useState<string>(() => makeDraftHash());
  const [loading, setLoading] = useState(!isNew);
  const [saving, setSaving] = useState(false);

  const [form, setForm] = useState<Record<string, unknown>>({
    tenvi: "",
    tenkhongdauvi: "",
    motanganvi: "",
    motavi: "",
    noidungvi: "",
    photo: "",
    icon: "",
    masp: "",
    gia: 0,
    giamoi: 0,
    giakm: 0,
    id_list: 0,
    id_cat: 0,
    link: "",
    link_video: "",
    diachi: "",
    nghenghiep: "",
    video: "",
    stt: 1,
    hienthi: 1,
    noibat: 0,
    sites: "main",
  });

  const [seo, setSeo] = useState<{
    titlevi: string;
    keywordsvi: string;
    descriptionvi: string;
  }>({
    titlevi: "",
    keywordsvi: "",
    descriptionvi: "",
  });

  const [ratingFloor, setRatingFloor] = useState<string>("");
  const [ratingSummary, setRatingSummary] = useState<Record<string, unknown> | null>(null);
  const [slugAvailable, setSlugAvailable] = useState<boolean | null>(null);

  const [listOptions, setListOptions] = useState<CategoryOption[]>([]);
  const [catOptions, setCatOptions] = useState<CategoryOption[]>([]);

  // Galleries grouped by val
  const galleryGroups = useMemo(
    () => Object.entries(typeCfg?.gallery || {}),
    [typeCfg?.gallery]
  );
  const [activeGalVal, setActiveGalVal] = useState<string>("");
  const [galleries, setGalleries] = useState<Array<Record<string, unknown>>>([]);
  const [uploadingGal, setUploadingGal] = useState(false);
  const [galDragOver, setGalDragOver] = useState(false);
  const galFileRef = useRef<HTMLInputElement | null>(null);

  useEffect(() => {
    if (galleryGroups.length === 0) {
      if (activeGalVal) setActiveGalVal("");
      return;
    }
    if (!activeGalVal || !galleryGroups.some(([k]) => k === activeGalVal)) {
      setActiveGalVal(galleryGroups[0][0]);
    }
  }, [galleryGroups, activeGalVal]);

  // Load categories
  useEffect(() => {
    if (!typeCfg?.list) return;
    apiFetch<{ items: Array<Record<string, unknown>> }>(
      `/api/catalog/${cleanRes}_list?type=${encodeURIComponent(type)}&page=1&page_size=100`
    )
      .then((res) =>
        setListOptions(
          (res.items || []).map((r) => ({
            id: Number(r.id),
            label: String(r.tenvi || `#${r.id}`),
          }))
        )
      )
      .catch(() => setListOptions([]));
  }, [cleanRes, type, typeCfg?.list]);

  useEffect(() => {
    const parentId = Number(form.id_list || 0);
    if (!typeCfg?.cat || parentId <= 0) {
      setCatOptions([]);
      return;
    }
    apiFetch<{ items: CategoryOption[] }>(
      `/api/admin/categories?table=${cleanRes}_cat&level=0&parent_id=${parentId}&type=${encodeURIComponent(type)}`
    )
      .then((res) => setCatOptions(res.items || []))
      .catch(() => setCatOptions([]));
  }, [cleanRes, type, typeCfg?.cat, form.id_list]);

  // Load existing content item
  useEffect(() => {
    if (isNew) {
      setLoading(false);
      return;
    }
    setLoading(true);
    apiFetch<{
      item: Record<string, unknown>;
      seo: Record<string, unknown> | null;
      galleries: Array<Record<string, unknown>>;
      rating_summary?: Record<string, unknown>;
    }>(
      isDedicatedApi
        ? `${contentApiBase}/${recordId}`
        : `${contentApiBase}/${recordId}?type=${encodeURIComponent(type)}`
    )
      .then((res) => {
        setForm((prev) => ({ ...prev, ...(res.item || {}) }));
        if (res.seo) {
          setSeo({
            titlevi: String(res.seo.titlevi || ""),
            keywordsvi: String(res.seo.keywordsvi || ""),
            descriptionvi: String(res.seo.descriptionvi || ""),
          });
        }
        setGalleries(res.galleries || []);
        if (res.rating_summary) setRatingSummary(res.rating_summary);
      })
      .catch((err) => {
        toast.error(err instanceof Error ? err.message : "Không tải được nội dung");
        navigate(`/content/${cleanRes}/${type}`);
      })
      .finally(() => setLoading(false));
  }, [isNew, cleanRes, recordId, type, navigate, toast]);

  const loadScopedGallery = useCallback(
    async (valKey: string) => {
      if (!valKey) return;
      const qs = new URLSearchParams({
        com: cleanRes,
        type,
        kind: "man",
        val: valKey,
        page_size: "100",
      });
      if (isNew) qs.set("draft_hash", draftHash);
      else qs.set("parent_id", String(recordId));
      try {
        const res = await apiFetch<{ items: Array<Record<string, unknown>> }>(
          `/api/galleries?${qs.toString()}`
        );
        setGalleries((prev) => [
          ...prev.filter((g) => String(g.val || "") !== valKey),
          ...(res.items || []),
        ]);
      } catch {
        // ignore empty gallery
      }
    },
    [cleanRes, type, isNew, draftHash, recordId]
  );

  useEffect(() => {
    if (isNew && activeGalVal) {
      void loadScopedGallery(activeGalVal);
    }
  }, [isNew, activeGalVal, loadScopedGallery]);

  const checkSlug = async (slugVal: string) => {
    const clean = slugVal.trim();
    if (!clean) {
      setSlugAvailable(null);
      return;
    }
    try {
      const res = await apiFetch<{ available: boolean }>(
        `/api/admin/slug-check?slug=${encodeURIComponent(clean)}&record_id=${recordId}&resource=${cleanRes}`
      );
      setSlugAvailable(res.available);
    } catch {
      setSlugAvailable(null);
    }
  };

  const handleUploadGalleryFiles = async (files: FileList | File[], valKey: string) => {
    const targetVal = valKey || galleryGroups[0]?.[0] || type;
    const fileList = Array.from(files);
    if (fileList.length === 0) return;
    setUploadingGal(true);
    let uploadedCount = 0;
    try {
      for (const file of fileList) {
        const fd = new FormData();
        fd.append("file", file);
        fd.append("com", cleanRes);
        fd.append("type", type);
        fd.append("kind", "man");
        fd.append("val", targetVal);
        if (isNew) fd.append("draft_hash", draftHash);
        else fd.append("parent_id", String(recordId));
        await apiFetch("/api/galleries/upload", { method: "POST", body: fd });
        uploadedCount += 1;
      }
      toast.success(
        uploadedCount > 1
          ? `Đã tải ${uploadedCount} ảnh vào bộ sưu tập thành công`
          : "Đã tải ảnh vào bộ sưu tập thành công"
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Tải ảnh album thất bại");
    } finally {
      if (uploadedCount > 0) {
        await loadScopedGallery(targetVal);
      }
      setUploadingGal(false);
      if (galFileRef.current) galFileRef.current.value = "";
    }
  };

  const handleAddTextGalleryItem = async (valKey: string) => {
    const targetVal = valKey || galleryGroups[0]?.[0] || type;
    setUploadingGal(true);
    try {
      const qs = new URLSearchParams({
        com: cleanRes,
        type,
        kind: "man",
        val: targetVal,
      });
      if (isNew) qs.set("draft_hash", draftHash);
      else qs.set("parent_id", String(recordId));
      await apiFetch(`/api/galleries?${qs.toString()}`, {
        method: "POST",
        json: { items: [{ tenvi: "", link_video: "" }] },
      });
      toast.success("Đã thêm mục mới vào nhóm");
      await loadScopedGallery(targetVal);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thêm được mục mới");
    } finally {
      setUploadingGal(false);
    }
  };

  const handleUpdateGalleryItem = async (
    gid: number,
    valKey: string,
    patch: Record<string, unknown>
  ) => {
    const qs = new URLSearchParams({
      com: cleanRes,
      type,
      kind: "man",
      val: valKey,
    });
    if (isNew) qs.set("draft_hash", draftHash);
    else qs.set("parent_id", String(recordId));
    try {
      await apiFetch(`/api/galleries/${gid}?${qs.toString()}`, {
        method: "PATCH",
        json: { data: patch },
      });
      toast.success("Đã lưu thông tin mục album");
      await loadScopedGallery(valKey);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Cập nhật mục album thất bại");
    }
  };

  const handleDeleteGalleryItem = async (gid: number, valKey: string) => {
    const qs = new URLSearchParams({
      com: cleanRes,
      type,
      kind: "man",
      val: valKey,
    });
    if (isNew) qs.set("draft_hash", draftHash);
    else qs.set("parent_id", String(recordId));
    try {
      await apiFetch(`/api/galleries/${gid}?${qs.toString()}`, {
        method: "DELETE",
      });
      setGalleries((prev) => prev.filter((g) => Number(g.id) !== gid));
      toast.success("Đã xóa ảnh khỏi album");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xóa được ảnh album");
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!String(form.tenvi || "").trim()) {
      toast.error("Vui lòng nhập tiêu đề nội dung");
      return;
    }
    setSaving(true);
    try {
      const payloadData: Record<string, unknown> = {
        tenvi: String(form.tenvi || "").trim(),
        stt: Number(form.stt || 1),
        hienthi: Number(form.hienthi ?? 1) ? 1 : 0,
      };

      if (typeCfg?.slug) {
        payloadData.tenkhongdauvi =
          String(form.tenkhongdauvi || "").trim() ||
          vietnameseSlug(String(form.tenvi || ""));
      }
      if (typeCfg?.motangan) payloadData.motanganvi = String(form.motanganvi || "");
      if (typeCfg?.mota) payloadData.motavi = String(form.motavi || "");
      if (typeCfg?.noidung) payloadData.noidungvi = String(form.noidungvi || "");
      if (typeCfg?.images !== false) payloadData.photo = String(form.photo || "");
      if (typeCfg?.icon) payloadData.icon = String(form.icon || "");
      if (typeCfg?.ma) payloadData.masp = String(form.masp || "");
      if (typeCfg?.gia) payloadData.gia = Number(form.gia || 0);
      if (typeCfg?.giamoi) payloadData.giamoi = Number(form.giamoi || 0);
      if (typeCfg?.giakm) payloadData.giakm = Number(form.giakm || 0);
      if (typeCfg?.list) payloadData.id_list = Number(form.id_list || 0);
      if (typeCfg?.cat) payloadData.id_cat = Number(form.id_cat || 0);
      if (typeCfg?.link) payloadData.link = String(form.link || "");
      if (typeCfg?.video) payloadData.link_video = String(form.link_video || "");
      if (typeCfg?.diachi) payloadData.diachi = String(form.diachi || "");
      if (typeCfg?.nghenghiep) payloadData.nghenghiep = String(form.nghenghiep || "");
      if (typeCfg?.guide) {
        const guideProduct = String(form.diachi || "").trim();
        const guideLink = String(form.link || "").trim();
        const guideFile = String(form.video || "").trim();
        if (!guideProduct) {
          toast.error("Vui lòng chọn sản phẩm cho tài liệu HDSD");
          setSaving(false);
          return;
        }
        if (!guideLink && !guideFile) {
          toast.error("Cần tải lên tệp PDF hoặc nhập liên kết tài liệu/video");
          setSaving(false);
          return;
        }
        payloadData.diachi = guideProduct;
        payloadData.nghenghiep = String(form.nghenghiep || "") || "Tài liệu chung";
        payloadData.link = guideLink;
        payloadData.video = guideFile;
      }
      if (typeCfg?.sites) {
        const allowedCodes = selectableSites.map((s) => s.code);
        const chosenSites = parsePublicSites(form.sites).filter(
          (code) => allowedCodes.length === 0 || allowedCodes.includes(code)
        );
        if (chosenSites.length === 0) {
          toast.error("Vui lòng chọn ít nhất một website để đăng");
          setSaving(false);
          return;
        }
        payloadData.sites = chosenSites.join(",");
      }

      for (const key of Object.keys(typeCfg?.check || {})) {
        payloadData[key] = Number(form[key] || 0) ? 1 : 0;
      }

      const body: Record<string, unknown> = {
        data: payloadData,
      };
      if (typeCfg?.seo) {
        body.seo = seo;
      }
      if (isNew && galleryGroups.length > 0) {
        body.gallery_hash = draftHash;
      }
      if (typeCfg?.danhgia && ratingFloor) {
        body.rating_floor = Number(ratingFloor);
      }

      if (isNew) {
        await apiFetch(
          isDedicatedApi
            ? contentApiBase
            : `${contentApiBase}?type=${encodeURIComponent(type)}`,
          {
            method: "POST",
            json: body,
          }
        );
        toast.success("Đã tạo mới nội dung thành công");
      } else {
        await apiFetch(
          isDedicatedApi
            ? `${contentApiBase}/${recordId}`
            : `${contentApiBase}/${recordId}?type=${encodeURIComponent(type)}`,
          {
            method: "PATCH",
            json: body,
          }
        );
        toast.success("Đã cập nhật nội dung thành công");
      }
      navigate(`/content/${cleanRes}/${type}`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu nội dung thất bại");
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <div className="py-20 flex flex-col items-center justify-center text-slate-400">
        <Loader2 className="w-7 h-7 animate-spin text-[#1267CC] mb-2" />
        <p className="text-xs">Đang tải chi tiết bài viết...</p>
      </div>
    );
  }

  const activeGalCfg: GallerySubConfig | undefined = activeGalVal
    ? typeCfg?.gallery?.[activeGalVal]
    : undefined;
  const scopedGalItems = galleries.filter(
    (g) => String(g.val || type) === activeGalVal
  );

  return (
    <form onSubmit={handleSave} className="space-y-6">
      {/* Top Action Bar */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link
            to={`/content/${cleanRes}/${type}`}
            className="rounded-xl border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50"
          >
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <div>
            <p className="text-xs font-semibold text-[#1267CC]">
              {typeCfg?.title_main || type}
            </p>
            <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900">
              {isNew ? "Thêm mới nội dung" : `Chỉnh sửa #${recordId}`}
            </h1>
          </div>
        </div>

        <div className="flex items-center gap-2.5">
          <Link
            to={`/content/${cleanRes}/${type}`}
            className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            Hủy
          </Link>
          <button
            type="submit"
            disabled={saving}
            className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 text-xs sm:text-sm font-bold text-white shadow-sm hover:bg-blue-700 disabled:opacity-50"
          >
            {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
            {saving ? "Đang lưu..." : "Lưu nội dung"}
          </button>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Main Column */}
        <div className="lg:col-span-8 xl:col-span-9 space-y-6">
          <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-slate-900 border-b border-slate-100 pb-3">
              Thông tin chính
            </h2>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                Tiêu đề (Tiếng Việt) <span className="text-rose-600">*</span>
              </label>
              <input
                type="text"
                required
                value={String(form.tenvi || "")}
                onChange={(e) => {
                  const val = e.target.value;
                  setForm((prev) => ({
                    ...prev,
                    tenvi: val,
                    ...(isNew && typeCfg?.slug
                      ? { tenkhongdauvi: vietnameseSlug(val) }
                      : {}),
                  }));
                }}
                placeholder="Nhập tiêu đề sản phẩm / bài viết..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-medium text-slate-900 focus:border-[#1267CC] focus:outline-none"
              />
            </div>

            {typeCfg?.slug && (
              <div>
                <div className="flex items-center justify-between mb-1.5">
                  <label className="text-xs font-bold text-slate-700">
                    Đường dẫn tĩnh (Slug URL)
                  </label>
                  <button
                    type="button"
                    onClick={() => {
                      const generated = vietnameseSlug(String(form.tenvi || ""));
                      setForm((prev) => ({ ...prev, tenkhongdauvi: generated }));
                      void checkSlug(generated);
                    }}
                    className="text-[11px] font-semibold text-[#1267CC] hover:underline"
                  >
                    Tạo lại từ tiêu đề
                  </button>
                </div>
                <div className="flex items-center gap-2">
                  <input
                    type="text"
                    value={String(form.tenkhongdauvi || "")}
                    onChange={(e) => {
                      setForm((prev) => ({ ...prev, tenkhongdauvi: e.target.value }));
                      setSlugAvailable(null);
                    }}
                    onBlur={(e) => void checkSlug(e.target.value)}
                    placeholder="duong-dan-bai-viet"
                    className="flex-1 rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-mono text-slate-800 focus:border-[#1267CC] focus:outline-none"
                  />
                  {slugAvailable === true && (
                    <Badge tone="green">
                      <CheckCircle2 className="w-3.5 h-3.5" /> Hợp lệ
                    </Badge>
                  )}
                  {slugAvailable === false && (
                    <Badge tone="red">
                      <AlertTriangle className="w-3.5 h-3.5" /> Đã trùng
                    </Badge>
                  )}
                </div>
              </div>
            )}

            {typeCfg?.guide && (
              <div className="rounded-xl border border-sky-200 bg-sky-50/60 p-4 space-y-4">
                <div>
                  <p className="text-sm font-bold text-slate-900">Thông tin tài liệu hướng dẫn</p>
                  <p className="text-[11px] text-slate-500">
                    Tài liệu sẽ tự hiển thị trong mục Hướng dẫn sử dụng của website tương ứng, theo giao diện riêng của website đó.
                  </p>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Sản phẩm *</label>
                    <select
                      value={String(form.diachi || "")}
                      onChange={(e) => setForm((p) => ({ ...p, diachi: e.target.value }))}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs"
                    >
                      <option value="">-- Chọn sản phẩm --</option>
                      {(typeCfg.guide_products ?? []).map((p) => (
                        <option key={p.key} value={p.key}>{p.label}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">Đối tượng sử dụng</label>
                    <select
                      value={String(form.nghenghiep || "Tài liệu chung")}
                      onChange={(e) => setForm((p) => ({ ...p, nghenghiep: e.target.value }))}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs"
                    >
                      {(typeCfg.guide_audiences ?? []).map((a) => (
                        <option key={a} value={a}>{a}</option>
                      ))}
                    </select>
                  </div>
                </div>
                <MediaUploadField
                  bucket={String(typeCfg.file_bucket || "file")}
                  value={String(form.video || "")}
                  onChange={(fn) => setForm((p) => ({ ...p, video: fn }))}
                  label="Tệp tài liệu PDF"
                  hint="Chỉ nhận PDF, tối đa 25 MB. Nếu là Word hoặc video, hãy nhập liên kết bên dưới."
                  accept=".pdf,application/pdf"
                  allowLibraryPick={false}
                />
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Hoặc liên kết tài liệu / video (Google Drive, YouTube...)
                  </label>
                  <input
                    type="text"
                    value={String(form.link || "")}
                    onChange={(e) => setForm((p) => ({ ...p, link: e.target.value }))}
                    placeholder="https://..."
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs"
                  />
                  <p className="mt-1 text-[11px] text-slate-500">Nếu có cả tệp PDF và liên kết, website sẽ ưu tiên mở tệp PDF.</p>
                </div>
              </div>
            )}

            {/* Extra text fields */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              {typeCfg?.ma && (
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Mã sản phẩm
                  </label>
                  <input
                    type="text"
                    value={String(form.masp || "")}
                    onChange={(e) => setForm((p) => ({ ...p, masp: e.target.value }))}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                  />
                </div>
              )}
              {typeCfg?.link && (
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Liên kết ngoài (URL)
                  </label>
                  <input
                    type="text"
                    value={String(form.link || "")}
                    onChange={(e) => setForm((p) => ({ ...p, link: e.target.value }))}
                    placeholder="https://..."
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                  />
                </div>
              )}
              {typeCfg?.video && (
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Link Video YouTube
                  </label>
                  <input
                    type="text"
                    value={String(form.link_video || "")}
                    onChange={(e) => setForm((p) => ({ ...p, link_video: e.target.value }))}
                    placeholder="https://www.youtube.com/watch?v=..."
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                  />
                </div>
              )}
              {typeCfg?.nghenghiep && (
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Nghề nghiệp / Chức vụ
                  </label>
                  <input
                    type="text"
                    value={String(form.nghenghiep || "")}
                    onChange={(e) => setForm((p) => ({ ...p, nghenghiep: e.target.value }))}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                  />
                </div>
              )}
              {typeCfg?.diachi && (
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Địa chỉ / Đơn vị
                  </label>
                  <input
                    type="text"
                    value={String(form.diachi || "")}
                    onChange={(e) => setForm((p) => ({ ...p, diachi: e.target.value }))}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                  />
                </div>
              )}
            </div>

            {(typeCfg?.gia || typeCfg?.giamoi || typeCfg?.giakm) && (
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
                {typeCfg?.gia && (
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">
                      Giá gốc (VNĐ)
                    </label>
                    <input
                      type="number"
                      min={0}
                      value={Number(form.gia || 0)}
                      onChange={(e) =>
                        setForm((p) => ({ ...p, gia: Number(e.target.value || 0) }))
                      }
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold"
                    />
                  </div>
                )}
                {typeCfg?.giamoi && (
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">
                      Giá khuyến mãi (VNĐ)
                    </label>
                    <input
                      type="number"
                      min={0}
                      value={Number(form.giamoi || 0)}
                      onChange={(e) =>
                        setForm((p) => ({ ...p, giamoi: Number(e.target.value || 0) }))
                      }
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold"
                    />
                  </div>
                )}
                {typeCfg?.giakm && (
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">
                      Chiết khấu (%)
                    </label>
                    <input
                      type="number"
                      min={0}
                      max={100}
                      value={Number(form.giakm || 0)}
                      onChange={(e) =>
                        setForm((p) => ({ ...p, giakm: Number(e.target.value || 0) }))
                      }
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-semibold"
                    />
                  </div>
                )}
              </div>
            )}

            {typeCfg?.motangan && (
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1.5">
                  Mô tả ngắn
                </label>
                <textarea
                  rows={2}
                  value={String(form.motanganvi || "")}
                  onChange={(e) => setForm((p) => ({ ...p, motanganvi: e.target.value }))}
                  className="w-full rounded-xl border border-slate-300 p-3 text-xs text-slate-800 focus:border-[#1267CC] focus:outline-none"
                />
              </div>
            )}

            {typeCfg?.mota &&
              (typeCfg.mota_cke ? (
                <RichTextEditor
                  label="Mô tả tổng quan"
                  value={String(form.motavi || "")}
                  onChange={(html) => setForm((p) => ({ ...p, motavi: html }))}
                  defaultKeyword={String(form.tenvi || "")}
                  aiSection="mota"
                  minHeight="200px"
                  bucket={bucket}
                />
              ) : (
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1.5">
                    Mô tả
                  </label>
                  <textarea
                    rows={5}
                    value={String(form.motavi || "")}
                    onChange={(e) => setForm((p) => ({ ...p, motavi: e.target.value }))}
                    className="w-full rounded-xl border border-slate-300 p-3 text-xs text-slate-800 focus:border-[#1267CC] focus:outline-none"
                  />
                </div>
              ))}

            {typeCfg?.noidung && (
              <RichTextEditor
                label="Nội dung chi tiết"
                value={String(form.noidungvi || "")}
                onChange={(html) => setForm((p) => ({ ...p, noidungvi: html }))}
                defaultKeyword={String(form.tenvi || "")}
                aiSection="noidung"
                minHeight="560px"
                bucket={bucket}
              />
            )}
          </div>

          {/* Multi-group Gallery Manager */}
          {galleryGroups.length > 0 && (
            <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Images className="w-4 h-4 text-[#1267CC]" />
                  Bộ sưu tập / Tài liệu đính kèm
                </h2>

                <div className="flex flex-wrap gap-1.5">
                  {galleryGroups.map(([valKey, gCfg]) => (
                    <button
                      key={valKey}
                      type="button"
                      onClick={() => {
                        setActiveGalVal(valKey);
                        void loadScopedGallery(valKey);
                      }}
                      className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${
                        activeGalVal === valKey
                          ? "bg-[#1267CC] text-white"
                          : "bg-slate-100 text-slate-700 hover:bg-slate-200"
                      }`}
                    >
                      {gCfg.title_main_photo}
                    </button>
                  ))}
                </div>
              </div>

              {activeGalCfg && (() => {
                const isTextOrVideoOnlyGal = Boolean(
                  activeGalCfg.video_photo && !activeGalCfg.images_photo
                );
                return (
                <div className="space-y-4">
                  <div
                    onDragOver={(e) => {
                      if (isTextOrVideoOnlyGal) return;
                      e.preventDefault();
                      setGalDragOver(true);
                    }}
                    onDragLeave={() => setGalDragOver(false)}
                    onDrop={(e) => {
                      if (isTextOrVideoOnlyGal) return;
                      e.preventDefault();
                      setGalDragOver(false);
                      if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
                        void handleUploadGalleryFiles(e.dataTransfer.files, activeGalVal);
                      }
                    }}
                    className={`flex items-center justify-between rounded-xl border border-dashed p-4 transition ${
                      galDragOver
                        ? "bg-blue-50/70 border-[#1267CC]"
                        : "bg-slate-50 border-slate-300"
                    }`}
                  >
                    <div>
                      <p className="text-xs font-bold text-slate-800">
                        {activeGalCfg.title_main_photo}
                      </p>
                      <p className="text-[11px] text-slate-500">
                        {isTextOrVideoOnlyGal
                          ? activeGalCfg.title_sub_photo || "Thêm tiêu đề và giá trị/liên kết cho nhóm này."
                          : "Hỗ trợ kéo thả hoặc chọn nhiều ảnh cùng lúc (JPG, PNG, WEBP, GIF)."}
                      </p>
                    </div>
                    <div>
                      {isTextOrVideoOnlyGal ? (
                        <button
                          type="button"
                          disabled={uploadingGal}
                          onClick={() => void handleAddTextGalleryItem(activeGalVal)}
                          className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-3.5 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
                        >
                          {uploadingGal ? (
                            <Loader2 className="w-3.5 h-3.5 animate-spin" />
                          ) : (
                            <Plus className="w-3.5 h-3.5" />
                          )}
                          Thêm mục mới
                        </button>
                      ) : (
                        <>
                          <input
                            ref={galFileRef}
                            type="file"
                            multiple
                            accept=".jpg,.jpeg,.jfif,.png,.gif,.webp,image/jpeg,image/png,image/gif,image/webp"
                            className="hidden"
                            onChange={(e) => {
                              if (e.target.files && e.target.files.length > 0) {
                                void handleUploadGalleryFiles(e.target.files, activeGalVal);
                              }
                            }}
                          />
                          <button
                            type="button"
                            disabled={uploadingGal}
                            onClick={() => galFileRef.current?.click()}
                            className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-3.5 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
                          >
                            {uploadingGal ? (
                              <Loader2 className="w-3.5 h-3.5 animate-spin" />
                            ) : (
                              <Upload className="w-3.5 h-3.5" />
                            )}
                            Tải ảnh vào nhóm này
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  {scopedGalItems.length === 0 ? (
                    <p className="text-center text-xs text-slate-400 py-4">
                      Nhóm này chưa có mục nào.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {scopedGalItems.map((g) => {
                        const gid = Number(g.id);
                        const hasPhoto = Boolean(String(g.photo || "").trim());
                        return (
                          <div
                            key={gid}
                            className="flex gap-3 rounded-xl border border-slate-200 p-3 bg-white"
                          >
                            {(!isTextOrVideoOnlyGal || hasPhoto) && (
                              <div className="h-20 w-24 shrink-0 overflow-hidden rounded-lg border border-slate-200 bg-slate-50">
                                <AuthenticatedImage
                                  bucket={bucket}
                                  filename={String(g.photo || "")}
                                  spec="200x160x1"
                                  className="h-full w-full object-cover"
                                />
                              </div>
                            )}
                            <div className="flex-1 min-w-0 space-y-1.5">
                              <input
                                type="text"
                                defaultValue={String(g.tenvi || "")}
                                placeholder="Tiêu đề / chú thích..."
                                onBlur={(e) => {
                                  if (e.target.value !== String(g.tenvi || "")) {
                                    void handleUpdateGalleryItem(gid, activeGalVal, {
                                      tenvi: e.target.value,
                                    });
                                  }
                                }}
                                className="w-full rounded-lg border border-slate-200 px-2.5 py-1 text-xs"
                              />
                              {activeGalCfg.video_photo && (
                                <input
                                  type="text"
                                  defaultValue={String(g.link_video || "")}
                                  placeholder={activeGalCfg.video_label || "Link Video..."}
                                  onBlur={(e) => {
                                    if (e.target.value !== String(g.link_video || "")) {
                                      void handleUpdateGalleryItem(gid, activeGalVal, {
                                        link_video: e.target.value,
                                      });
                                    }
                                  }}
                                  className="w-full rounded-lg border border-slate-200 px-2.5 py-1 text-xs"
                                />
                              )}
                              <div className="flex items-center justify-between pt-1">
                                <span className="text-[11px] text-slate-400">
                                  STT: {Number(g.stt || 1)}
                                </span>
                                <button
                                  type="button"
                                  onClick={() =>
                                    void handleDeleteGalleryItem(gid, activeGalVal)
                                  }
                                  className="text-xs font-semibold text-rose-600 hover:underline"
                                >
                                  Xóa
                                </button>
                              </div>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                  )}
                </div>
                );
              })()}
            </div>
          )}

          {/* SEO Card */}
          {typeCfg?.seo && (
            <div className="rounded-2xl border border-slate-200/80 bg-white p-6 shadow-xs space-y-4">
              <div className="flex items-center justify-between border-b border-slate-100 pb-3">
                <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                  <Globe className="w-4 h-4 text-[#1267CC]" />
                  Tối ưu hóa Công cụ Tìm kiếm (Google SEO)
                </h2>
                <button
                  type="button"
                  onClick={() => {
                    const cleanDesc = String(form.motanganvi || form.motavi || "")
                      .replace(/<[^>]+>/g, " ")
                      .replace(/\s+/g, " ")
                      .trim()
                      .slice(0, 160);
                    setSeo({
                      titlevi: String(form.tenvi || "").slice(0, 70),
                      keywordsvi: String(form.tenvi || ""),
                      descriptionvi: cleanDesc,
                    });
                  }}
                  className="text-xs font-semibold text-[#1267CC] hover:underline"
                >
                  Tự động lấy từ nội dung bài
                </button>
              </div>

              {/* Google SERP Preview */}
              <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-4">
                <p className="text-[11px] uppercase font-bold text-slate-400 mb-1">
                  Xem trước kết quả tìm kiếm Google
                </p>
                <p className="text-base font-semibold text-[#1a0dab] truncate">
                  {seo.titlevi || String(form.tenvi || "Tiêu đề trang trên Google")}
                </p>
                <p className="text-xs text-emerald-700 truncate">
                  https://titkul.vn/{String(form.tenkhongdauvi || "duong-dan")}
                </p>
                <p className="text-xs text-slate-600 line-clamp-2 mt-1">
                  {seo.descriptionvi ||
                    "Mô tả chuẩn SEO giúp tăng tỷ lệ nhấp chuột (CTR) khi khách hàng tìm kiếm trên Google..."}
                </p>
              </div>

              <div className="space-y-3">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    SEO Title ({seo.titlevi.length}/70 ký tự)
                  </label>
                  <input
                    type="text"
                    value={seo.titlevi}
                    onChange={(e) => setSeo((s) => ({ ...s, titlevi: e.target.value }))}
                    className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    SEO Keywords
                  </label>
                  <input
                    type="text"
                    value={seo.keywordsvi}
                    onChange={(e) => setSeo((s) => ({ ...s, keywordsvi: e.target.value }))}
                    className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    SEO Description ({seo.descriptionvi.length}/160 ký tự)
                  </label>
                  <textarea
                    rows={3}
                    value={seo.descriptionvi}
                    onChange={(e) =>
                      setSeo((s) => ({ ...s, descriptionvi: e.target.value }))
                    }
                    className="w-full rounded-xl border border-slate-300 p-3 text-xs"
                  />
                </div>
              </div>
            </div>
          )}
        </div>

        {/* Right Sidebar Column */}
        <div className="lg:col-span-4 xl:col-span-3 space-y-6">
          {/* Categories & Visibility */}
          <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs space-y-4">
            <h2 className="text-sm font-bold text-slate-900 border-b border-slate-100 pb-2.5">
              Phân loại & Hiển thị
            </h2>

            {typeCfg?.list && (
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  {typeCfg.title_main_list || "Danh mục cấp 1"}
                </label>
                <select
                  value={Number(form.id_list || 0)}
                  onChange={(e) =>
                    setForm((p) => ({
                      ...p,
                      id_list: Number(e.target.value),
                      id_cat: 0,
                    }))
                  }
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-medium"
                >
                  <option value={0}>— Chọn danh mục cấp 1 —</option>
                  {listOptions.map((opt) => (
                    <option key={opt.id} value={opt.id}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {typeCfg?.cat && (
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  {typeCfg.title_main_cat || "Danh mục cấp 2"}
                </label>
                <select
                  value={Number(form.id_cat || 0)}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, id_cat: Number(e.target.value) }))
                  }
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-medium"
                >
                  <option value={0}>— Chọn danh mục cấp 2 —</option>
                  {catOptions.map((opt) => (
                    <option key={opt.id} value={opt.id}>
                      {opt.label}
                    </option>
                  ))}
                </select>
              </div>
            )}

            <div className="flex items-center justify-between pt-1">
              <span className="text-xs font-semibold text-slate-700">Hiển thị công khai</span>
              <Switch
                checked={Number(form.hienthi ?? 1) > 0}
                onChange={(next) => setForm((p) => ({ ...p, hienthi: next ? 1 : 0 }))}
              />
            </div>

            {typeCfg?.sites && selectableSites.length > 0 && (
              <PublicSitesPicker
                sites={selectableSites}
                value={parsePublicSites(form.sites).filter((c) =>
                  selectableSites.some((s) => s.code === c)
                )}
                onChange={(next) => setForm((p) => ({ ...p, sites: next.join(",") }))}
              />
            )}

            {Object.entries(typeCfg?.check || {}).map(([key, label]) => (
              <div key={key} className="flex items-center justify-between">
                <span className="text-xs font-semibold text-slate-700">{label}</span>
                <Switch
                  checked={Number(form[key] || 0) > 0}
                  onChange={(next) => setForm((p) => ({ ...p, [key]: next ? 1 : 0 }))}
                />
              </div>
            ))}

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Số thứ tự ưu tiên (STT)
              </label>
              <input
                type="number"
                min={0}
                value={Number(form.stt || 1)}
                onChange={(e) => setForm((p) => ({ ...p, stt: Number(e.target.value || 1) }))}
                className="w-28 rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold"
              />
            </div>
          </div>

          {/* Cover Image & Icon */}
          {typeCfg?.images !== false && (
            <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs space-y-4">
              <MediaUploadField
                bucket={bucket}
                value={String(form.photo || "")}
                onChange={(filename) => setForm((p) => ({ ...p, photo: filename }))}
                label="Ảnh đại diện"
                hint={
                  typeCfg?.width && typeCfg?.height
                    ? `${typeCfg.width}×${typeCfg.height}px`
                    : undefined
                }
              />

              {typeCfg?.icon && (
                <MediaUploadField
                  bucket={bucket}
                  value={String(form.icon || "")}
                  onChange={(filename) => setForm((p) => ({ ...p, icon: filename }))}
                  label="Biểu tượng (Icon phụ)"
                />
              )}
            </div>
          )}

          {/* Product Rating Floor */}
          {typeCfg?.danhgia && (
            <div className="rounded-2xl border border-slate-200/80 bg-white p-5 shadow-xs space-y-3">
              <h3 className="text-sm font-bold text-slate-900 flex items-center gap-1.5">
                <Star className="w-4 h-4 text-amber-500" />
                Đánh giá Sao Sản phẩm
              </h3>
              {ratingSummary && (
                <p className="text-xs text-slate-600">
                  Trung bình hiện tại:{" "}
                  <strong>{String(ratingSummary.average || 0)} ★</strong> (
                  {String(ratingSummary.count || 0)} lượt đánh giá)
                </p>
              )}
              <div>
                <label className="block text-xs font-semibold text-slate-700 mb-1">
                  Nâng mức sao tối thiểu (Tùy chọn)
                </label>
                <select
                  value={ratingFloor}
                  onChange={(e) => setRatingFloor(e.target.value)}
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                >
                  <option value="">Giữ nguyên đánh giá hiện tại</option>
                  <option value="4">Tối thiểu 4 sao</option>
                  <option value="5">Tối thiểu 5 sao</option>
                </select>
              </div>
            </div>
          )}
        </div>
      </div>
    </form>
  );
}

/* ============================================================================
 * 3. CATALOG MANAGER PAGE (Hierarchical Categories: _list, _cat, _item, _sub)
 * ========================================================================== */
export function CatalogManagerPage() {
  const { catalogResource = "product_list", type = "san-pham" } = useParams<{
    catalogResource: string;
    type: string;
  }>();
  const { config, toast, confirmAction } = useApp();

  const isProduct = catalogResource.startsWith("product_");
  const baseModule = isProduct ? "product" : "news";
  const levelSuffix = catalogResource.replace(/^(product_|news_)/, ""); // list | cat | item | sub
  const typeCfg = config?.modules?.[baseModule]?.[type];
  const bucket = typeCfg?.bucket || baseModule;

  const titleLabel =
    (typeCfg?.[`title_main_${levelSuffix}`] as string) ||
    `Danh mục (${catalogResource})`;

  const [items, setItems] = useState<Array<Record<string, unknown>>>([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [keyword, setKeyword] = useState("");
  const [loading, setLoading] = useState(true);
  const [parentListOptions, setParentListOptions] = useState<CategoryOption[]>([]);

  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    tenvi: "",
    tenkhongdauvi: "",
    motavi: "",
    photo: "",
    id_list: 0,
    stt: 1,
    hienthi: 1,
  });
  const [seo, setSeo] = useState({ titlevi: "", keywordsvi: "", descriptionvi: "" });

  const loadCatalog = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams({
        type,
        page: String(page),
        page_size: "25",
      });
      if (keyword) qs.set("keyword", keyword);
      const res = await apiFetch<{
        items: Array<Record<string, unknown>>;
        total: number;
      }>(`/api/catalog/${catalogResource}?${qs.toString()}`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được danh mục");
    } finally {
      setLoading(false);
    }
  }, [catalogResource, type, page, keyword, toast]);

  useEffect(() => {
    void loadCatalog();
  }, [loadCatalog]);

  useEffect(() => {
    if (levelSuffix === "list") return;
    apiFetch<{ items: Array<Record<string, unknown>> }>(
      `/api/catalog/${baseModule}_list?type=${encodeURIComponent(type)}&page=1&page_size=100`
    )
      .then((res) =>
        setParentListOptions(
          (res.items || []).map((r) => ({
            id: Number(r.id),
            label: String(r.tenvi || `#${r.id}`),
          }))
        )
      )
      .catch(() => setParentListOptions([]));
  }, [baseModule, levelSuffix, type]);

  const openEditor = async (recordId?: number) => {
    if (!recordId) {
      setEditingId(null);
      setForm({
        tenvi: "",
        tenkhongdauvi: "",
        motavi: "",
        photo: "",
        id_list: 0,
        stt: 1,
        hienthi: 1,
      });
      setSeo({ titlevi: "", keywordsvi: "", descriptionvi: "" });
      setModalOpen(true);
      return;
    }
    try {
      const res = await apiFetch<{
        item: Record<string, unknown>;
        seo: Record<string, unknown> | null;
      }>(`/api/catalog/${catalogResource}/${recordId}?type=${encodeURIComponent(type)}`);
      setEditingId(recordId);
      setForm({
        tenvi: String(res.item.tenvi || ""),
        tenkhongdauvi: String(res.item.tenkhongdauvi || ""),
        motavi: String(res.item.motavi || ""),
        photo: String(res.item.photo || ""),
        id_list: Number(res.item.id_list || 0),
        stt: Number(res.item.stt || 1),
        hienthi: Number(res.item.hienthi ?? 1),
      });
      setSeo({
        titlevi: String(res.seo?.titlevi || ""),
        keywordsvi: String(res.seo?.keywordsvi || ""),
        descriptionvi: String(res.seo?.descriptionvi || ""),
      });
      setModalOpen(true);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được mục danh mục");
    }
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form.tenvi.trim()) {
      toast.error("Vui lòng nhập tên danh mục");
      return;
    }
    setSaving(true);
    try {
      const data: Record<string, unknown> = {
        tenvi: form.tenvi.trim(),
        tenkhongdauvi: form.tenkhongdauvi.trim() || vietnameseSlug(form.tenvi),
        stt: form.stt,
        hienthi: form.hienthi ? 1 : 0,
      };
      if (form.photo) data.photo = form.photo;
      if (form.motavi) data.motavi = form.motavi;
      if (levelSuffix !== "list") data.id_list = form.id_list;

      if (editingId) {
        await apiFetch(
          `/api/catalog/${catalogResource}/${editingId}?type=${encodeURIComponent(type)}`,
          { method: "PATCH", json: { data, seo } }
        );
        toast.success("Đã cập nhật danh mục");
      } else {
        await apiFetch(`/api/catalog/${catalogResource}?type=${encodeURIComponent(type)}`, {
          method: "POST",
          json: { data, seo },
        });
        toast.success("Đã tạo danh mục mới");
      }
      setModalOpen(false);
      void loadCatalog();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu danh mục thất bại");
    } finally {
      setSaving(false);
    }
  };

  const handleDelete = async (id: number, label: string) => {
    const ok = await confirmAction({
      title: "Xóa danh mục",
      description: `Bạn có chắc muốn xóa danh mục "${label}"?`,
      confirmLabel: "Xóa",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/catalog/${catalogResource}/${id}?type=${encodeURIComponent(type)}`, {
        method: "DELETE",
      });
      toast.success("Đã xóa danh mục");
      void loadCatalog();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xóa thất bại");
    }
  };

  const handleToggle = async (id: number) => {
    try {
      const res = await apiFetch<{ value: number }>("/api/admin/status", {
        method: "POST",
        json: { resource: catalogResource, id, field: "hienthi", type },
      });
      setItems((prev) =>
        prev.map((r) => (Number(r.id) === id ? { ...r, hienthi: res.value } : r))
      );
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đổi được trạng thái");
    }
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <Link
            to={`/content/${baseModule}/${type}`}
            className="rounded-xl border border-slate-200 bg-white p-2 text-slate-600 hover:bg-slate-50"
          >
            <ArrowLeft className="w-5 h-5" />
          </Link>
          <div>
            <p className="text-xs font-semibold text-[#1267CC]">
              {typeCfg?.title_main || type}
            </p>
            <h1 className="text-2xl font-extrabold text-slate-900">{titleLabel}</h1>
          </div>
        </div>

        <button
          type="button"
          onClick={() => void openEditor()}
          className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs sm:text-sm font-bold text-white hover:bg-blue-700"
        >
          <Plus className="w-4 h-4" /> Thêm danh mục
        </button>
      </div>

      <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-xs">
        <div className="relative max-w-md">
          <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={keyword}
            onChange={(e) => {
              setKeyword(e.target.value);
              setPage(1);
            }}
            placeholder="Tìm tên danh mục..."
            className="w-full rounded-xl border border-slate-200 bg-slate-50 pl-9 pr-4 py-2 text-xs focus:border-[#1267CC] focus:bg-white focus:outline-none"
          />
        </div>
      </div>

      <div className="rounded-2xl border border-slate-200/80 bg-white shadow-xs overflow-hidden">
        <table className="w-full text-left border-collapse">
          <thead>
            <tr className="border-b border-slate-100 bg-slate-50 text-[11px] font-bold uppercase text-slate-500">
              <th className="py-3.5 px-4 w-16">STT</th>
              <th className="py-3.5 px-3">Tên danh mục</th>
              <th className="py-3.5 px-3">Đường dẫn (Slug)</th>
              <th className="py-3.5 px-3 text-center">Hiển thị</th>
              <th className="py-3.5 px-5 text-right">Thao tác</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 text-sm">
            {loading ? (
              <tr>
                <td colSpan={5} className="py-12 text-center text-xs text-slate-400">
                  Đang tải danh mục...
                </td>
              </tr>
            ) : items.length === 0 ? (
              <tr>
                <td colSpan={5} className="py-12 text-center text-xs text-slate-400">
                  Chưa có danh mục nào.
                </td>
              </tr>
            ) : (
              items.map((row) => {
                const id = Number(row.id);
                return (
                  <tr key={id} className="hover:bg-slate-50/70">
                    <td className="py-3 px-4 text-xs font-semibold text-slate-600">
                      {Number(row.stt || 1)}
                    </td>
                    <td className="py-3 px-3 font-bold text-slate-900">
                      {String(row.tenvi || `#${id}`)}
                    </td>
                    <td className="py-3 px-3 text-xs font-mono text-slate-500">
                      /{String(row.tenkhongdauvi || "")}
                    </td>
                    <td className="py-3 px-3 text-center">
                      <Switch
                        checked={Number(row.hienthi ?? 1) > 0}
                        onChange={() => void handleToggle(id)}
                      />
                    </td>
                    <td className="py-3 px-5 text-right">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => void openEditor(id)}
                          className="rounded-lg p-1.5 text-[#1267CC] hover:bg-blue-50"
                        >
                          <Edit3 className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDelete(id, String(row.tenvi || `#${id}`))}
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
        title={editingId ? `Sửa danh mục #${editingId}` : "Thêm danh mục mới"}
      >
        <form onSubmit={handleSave} className="space-y-4">
          {levelSuffix !== "list" && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Thuộc danh mục cấp 1
              </label>
              <select
                value={form.id_list}
                onChange={(e) => setForm((p) => ({ ...p, id_list: Number(e.target.value) }))}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
              >
                <option value={0}>— Chọn danh mục cha —</option>
                {parentListOptions.map((opt) => (
                  <option key={opt.id} value={opt.id}>
                    {opt.label}
                  </option>
                ))}
              </select>
            </div>
          )}

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Tên danh mục <span className="text-rose-600">*</span>
            </label>
            <input
              type="text"
              required
              value={form.tenvi}
              onChange={(e) => {
                const v = e.target.value;
                setForm((p) => ({
                  ...p,
                  tenvi: v,
                  ...(!editingId ? { tenkhongdauvi: vietnameseSlug(v) } : {}),
                }));
              }}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm"
            />
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">Slug URL</label>
            <input
              type="text"
              value={form.tenkhongdauvi}
              onChange={(e) => setForm((p) => ({ ...p, tenkhongdauvi: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-mono"
            />
          </div>

          <MediaUploadField
            bucket={bucket}
            value={form.photo}
            onChange={(fn) => setForm((p) => ({ ...p, photo: fn }))}
            label="Ảnh danh mục (Tùy chọn)"
          />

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

          <div className="border-t border-slate-100 pt-3 space-y-2.5">
            <p className="text-xs font-bold text-slate-800">Cấu hình SEO danh mục</p>
            <input
              type="text"
              placeholder="SEO Title"
              value={seo.titlevi}
              onChange={(e) => setSeo((s) => ({ ...s, titlevi: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
            />
            <textarea
              rows={2}
              placeholder="SEO Description"
              value={seo.descriptionvi}
              onChange={(e) => setSeo((s) => ({ ...s, descriptionvi: e.target.value }))}
              className="w-full rounded-xl border border-slate-300 p-2.5 text-xs"
            />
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
              Lưu danh mục
            </button>
          </div>
        </form>
      </Modal>
    </div>
  );
}

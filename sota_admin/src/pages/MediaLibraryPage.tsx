import React, { useCallback, useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import {
  apiFetch,
  fetchAuthenticatedBlob,
  formatBytes,
  formatUnixTime,
} from "../lib/api";
import { useApp } from "../context/AppContext";
import {
  AuthenticatedImage,
  Badge,
  MediaUploadField,
  Pagination,
} from "../components/UiKit";
import {
  HardDrive,
  Upload,
  Trash2,
  Copy,
  Stamp,
  Eye,
  Save,
  Loader2,
  FileText,
  Film,
  FolderOpen,
} from "lucide-react";

const BUCKETS = [
  { key: "product", label: "Sản phẩm (product)" },
  { key: "news", label: "Tin tức & Bài viết (news)" },
  { key: "photo", label: "Banner & Logo (photo)" },
  { key: "social", label: "Mạng xã hội (social)" },
  { key: "seopage", label: "Ảnh SEO (seopage)" },
  { key: "file", label: "Tài liệu đính kèm (file)" },
  { key: "tags", label: "Thẻ Tags (tags)" },
  { key: "color", label: "Màu sắc (color)" },
  { key: "sync", label: "OneSignal (sync)" },
  { key: "user", label: "Ảnh đại diện (user — Riêng tư)" },
];

const POSITION_GRID = [
  { pos: 1, label: "Trên Trái" },
  { pos: 2, label: "Trên Giữa" },
  { pos: 3, label: "Trên Phải" },
  { pos: 8, label: "Giữa Trái" },
  { pos: 9, label: "Chính Giữa" },
  { pos: 4, label: "Giữa Phải" },
  { pos: 7, label: "Dưới Trái" },
  { pos: 6, label: "Dưới Giữa" },
  { pos: 5, label: "Dưới Phải" },
];

export function MediaLibraryPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const { config, toast, confirmAction } = useApp();

  const activeTab = searchParams.get("tab") === "watermark"
    ? "watermark"
    : searchParams.get("tab") === "elfinder"
    ? "elfinder"
    : "library";

  const [bucket, setBucket] = useState("product");
  const [items, setItems] = useState<
    Array<{ filename: string; size: number; modified: number }>
  >([]);
  const [total, setTotal] = useState(0);
  const [page, setPage] = useState(1);
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const fileRef = useRef<HTMLInputElement | null>(null);

  // Watermark Studio state
  const [wmType, setWmType] = useState<"watermark" | "watermark-news">("watermark");
  const [wmPhoto, setWmPhoto] = useState("");
  const [wmPosition, setWmPosition] = useState(5);
  const [wmOpacity, setWmOpacity] = useState(70);
  const [wmPer, setWmPer] = useState(2);
  const [wmSmallPer, setWmSmallPer] = useState(3);
  const [wmMin, setWmMin] = useState(100);
  const [wmMax, setWmMax] = useState(600);
  const [savingWm, setSavingWm] = useState(false);

  const [previewBucket, setPreviewBucket] = useState("product");
  const [previewFilename, setPreviewFilename] = useState("");
  const [previewBlobUrl, setPreviewBlobUrl] = useState<string | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);

  // elFinder tree viewer
  const [elfFiles, setElfFiles] = useState<Array<Record<string, unknown>>>([]);
  const [loadingElf, setLoadingElf] = useState(false);

  const loadBucketFiles = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch<{
        items: Array<{ filename: string; size: number; modified: number }>;
        total: number;
      }>(`/api/media?bucket=${encodeURIComponent(bucket)}&page=${page}&page_size=24`);
      setItems(res.items || []);
      setTotal(res.total || 0);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được kho media");
    } finally {
      setLoading(false);
    }
  }, [bucket, page, toast]);

  useEffect(() => {
    if (activeTab === "library") {
      void loadBucketFiles();
    }
  }, [activeTab, loadBucketFiles]);

  // Load Watermark config
  useEffect(() => {
    if (activeTab !== "watermark") return;
    apiFetch<{
      item: Record<string, unknown> | null;
      options: Record<string, unknown>;
    }>(`/api/photos/static/${wmType}`)
      .then((res) => {
        setWmPhoto(String(res.item?.photo || ""));
        const wm =
          (res.options?.watermark as Record<string, unknown> | undefined) ||
          res.options ||
          {};
        setWmPosition(Number(wm.position || 5));
        setWmOpacity(Number(wm.opacity ?? 70));
        setWmPer(Number(wm.per || 2));
        setWmSmallPer(Number(wm.small_per || 3));
        setWmMin(Number(wm.min || 100));
        setWmMax(Number(wm.max || 600));
      })
      .catch(() => {
        // default fallback
      });
  }, [activeTab, wmType]);

  // Load elFinder init
  useEffect(() => {
    if (activeTab !== "elfinder" || !config?.runtime_flags?.elfinder_enabled) return;
    setLoadingElf(true);
    apiFetch<{ files?: Array<Record<string, unknown>> }>("/api/elfinder?cmd=open&init=1&tree=1")
      .then((res) => setElfFiles(res.files || []))
      .catch((err) =>
        toast.error(err instanceof Error ? err.message : "Không kết nối được elFinder API")
      )
      .finally(() => setLoadingElf(false));
  }, [activeTab, config?.runtime_flags?.elfinder_enabled, toast]);

  const handleUploadFiles = async (files: FileList) => {
    setUploading(true);
    try {
      for (const f of Array.from(files)) {
        const fd = new FormData();
        fd.append("bucket", bucket);
        fd.append("file", f);
        await apiFetch("/api/media/upload", { method: "POST", body: fd });
      }
      toast.success("Đã tải tệp lên kho Media");
      void loadBucketFiles();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Tải tệp thất bại");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const handleDeleteFile = async (filename: string) => {
    const ok = await confirmAction({
      title: "Xóa tệp khỏi kho Media",
      description: `Hệ thống sẽ kiểm tra toàn bộ bài viết, sản phẩm và mạng xã hội trước khi xóa "${filename}". Nếu tệp đang được sử dụng, hệ thống sẽ bảo vệ không cho xóa.`,
      confirmLabel: "Kiểm tra & Xóa",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(
        `/api/media/${encodeURIComponent(bucket)}/${encodeURIComponent(filename)}`,
        { method: "DELETE" }
      );
      toast.success("Đã xóa tệp không còn tham chiếu");
      void loadBucketFiles();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể xóa tệp");
    }
  };

  const handleSaveWatermark = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingWm(true);
    try {
      await apiFetch("/api/media/watermark/config", {
        method: "PUT",
        json: {
          type: wmType,
          photo_filename: wmPhoto || null,
          options: {
            watermark: {
              position: wmPosition,
              opacity: wmOpacity,
              per: wmPer,
              small_per: wmSmallPer,
              min: wmMin,
              max: wmMax,
            },
          },
        },
      });
      toast.success("Đã lưu cấu hình đóng dấu Watermark");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu cấu hình Watermark thất bại");
    } finally {
      setSavingWm(false);
    }
  };

  const handlePreviewWatermark = async () => {
    if (!wmPhoto) {
      toast.error("Vui lòng chọn ảnh dấu Watermark trước");
      return;
    }
    if (!previewFilename) {
      toast.error("Vui lòng chọn 1 ảnh mẫu để xem thử");
      return;
    }
    setLoadingPreview(true);
    try {
      const blob = await fetchAuthenticatedBlob("/api/media/watermark/preview", {
        method: "POST",
        body: JSON.stringify({
          type: wmType,
          source_bucket: previewBucket,
          source_filename: previewFilename,
          watermark_filename: wmPhoto,
          options: {
            watermark: {
              position: wmPosition,
              opacity: wmOpacity,
              per: wmPer,
              small_per: wmSmallPer,
              min: wmMin,
              max: wmMax,
            },
          },
        }),
      });
      if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl);
      setPreviewBlobUrl(URL.createObjectURL(blob));
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tạo được ảnh xem thử");
    } finally {
      setLoadingPreview(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <p className="text-xs font-semibold text-[#1267CC] flex items-center gap-1.5">
            <HardDrive className="w-3.5 h-3.5" /> Quản trị Tài nguyên Số
          </p>
          <h1 className="text-2xl font-extrabold text-slate-900 mt-0.5">
            Kho Media & Đóng dấu Watermark
          </h1>
        </div>

        <div className="inline-flex rounded-xl border border-slate-200 bg-white p-1">
          <button
            type="button"
            onClick={() => setSearchParams({ tab: "library" })}
            className={`rounded-lg px-4 py-2 text-xs font-bold ${
              activeTab === "library" ? "bg-[#071B43] text-white" : "text-slate-600"
            }`}
          >
            Kho Tệp Upload
          </button>
          <button
            type="button"
            onClick={() => setSearchParams({ tab: "watermark" })}
            className={`rounded-lg px-4 py-2 text-xs font-bold ${
              activeTab === "watermark" ? "bg-[#071B43] text-white" : "text-slate-600"
            }`}
          >
            Studio Watermark
          </button>
          {config?.runtime_flags?.elfinder_enabled && (
            <button
              type="button"
              onClick={() => setSearchParams({ tab: "elfinder" })}
              className={`rounded-lg px-4 py-2 text-xs font-bold ${
                activeTab === "elfinder" ? "bg-[#071B43] text-white" : "text-slate-600"
              }`}
            >
              Trình duyệt elFinder
            </button>
          )}
        </div>
      </div>

      {/* TAB 1: MEDIA LIBRARY */}
      {activeTab === "library" && (
        <div className="space-y-4">
          <div className="rounded-2xl border border-slate-200 bg-white p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-bold text-slate-600">Thư mục:</span>
              <select
                value={bucket}
                onChange={(e) => {
                  setBucket(e.target.value);
                  setPage(1);
                }}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-800"
              >
                {BUCKETS.map((b) => (
                  <option key={b.key} value={b.key}>
                    {b.label}
                  </option>
                ))}
              </select>
              <Badge tone="neutral">{total} tệp</Badge>
            </div>

            <div>
              <input
                ref={fileRef}
                type="file"
                multiple
                className="hidden"
                onChange={(e) => {
                  if (e.target.files && e.target.files.length > 0) {
                    void handleUploadFiles(e.target.files);
                  }
                }}
              />
              <button
                type="button"
                disabled={uploading}
                onClick={() => fileRef.current?.click()}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
              >
                {uploading ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Upload className="w-4 h-4" />
                )}
                Tải tệp vào upload/{bucket}
              </button>
            </div>
          </div>

          {loading ? (
            <div className="py-16 flex justify-center">
              <Loader2 className="w-7 h-7 animate-spin text-[#1267CC]" />
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center text-xs text-slate-400">
              Thư mục <code>upload/{bucket}</code> hiện đang trống.
            </div>
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-6 gap-3.5">
              {items.map((item) => {
                const isImg = /\.(jpg|jpeg|png|gif|webp)$/i.test(item.filename);
                const isVid = /\.(mp4|mov|webm)$/i.test(item.filename);
                return (
                  <div
                    key={item.filename}
                    className="group rounded-2xl border border-slate-200 bg-white overflow-hidden shadow-xs flex flex-col justify-between"
                  >
                    <div className="h-32 bg-slate-100 flex items-center justify-center overflow-hidden">
                      {isImg ? (
                        <AuthenticatedImage
                          bucket={bucket}
                          filename={item.filename}
                          spec="240x200x1"
                          className="h-full w-full object-cover"
                        />
                      ) : isVid ? (
                        <Film className="w-9 h-9 text-[#1267CC]" />
                      ) : (
                        <FileText className="w-9 h-9 text-slate-400" />
                      )}
                    </div>
                    <div className="p-3 space-y-1.5">
                      <p
                        className="text-xs font-mono font-semibold text-slate-800 truncate"
                        title={item.filename}
                      >
                        {item.filename}
                      </p>
                      <p className="text-[11px] text-slate-400">
                        {formatBytes(item.size)} • {formatUnixTime(item.modified)}
                      </p>
                      <div className="flex items-center justify-between pt-1 border-t border-slate-100">
                        <button
                          type="button"
                          onClick={() => {
                            void navigator.clipboard.writeText(
                              `upload/${bucket}/${item.filename}`
                            );
                            toast.success("Đã sao chép đường dẫn tệp");
                          }}
                          className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#1267CC] hover:underline"
                        >
                          <Copy className="w-3 h-3" /> Copy
                        </button>
                        <button
                          type="button"
                          onClick={() => void handleDeleteFile(item.filename)}
                          className="inline-flex items-center gap-1 text-[11px] font-semibold text-rose-600 hover:underline"
                        >
                          <Trash2 className="w-3 h-3" /> Xóa
                        </button>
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
        </div>
      )}

      {/* TAB 2: WATERMARK STUDIO */}
      {activeTab === "watermark" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <form
            onSubmit={handleSaveWatermark}
            className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-5"
          >
            <div className="flex items-center justify-between border-b border-slate-100 pb-3">
              <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
                <Stamp className="w-4 h-4 text-[#1267CC]" />
                Thông số Đóng dấu Ảnh
              </h2>
              <select
                value={wmType}
                onChange={(e) =>
                  setWmType(e.target.value as "watermark" | "watermark-news")
                }
                className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-bold"
              >
                <option value="watermark">Đóng dấu Sản phẩm (watermark)</option>
                <option value="watermark-news">Đóng dấu Tin tức (watermark-news)</option>
              </select>
            </div>

            <MediaUploadField
              bucket="photo"
              value={wmPhoto}
              onChange={setWmPhoto}
              label="Tệp Logo Đóng dấu (PNG nền trong suốt)"
            />

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-2">
                Vị trí đóng dấu trên ảnh (9 góc)
              </label>
              <div className="grid grid-cols-3 gap-2">
                {POSITION_GRID.map((cell) => (
                  <button
                    key={cell.pos}
                    type="button"
                    onClick={() => setWmPosition(cell.pos)}
                    className={`rounded-xl border py-2.5 text-xs font-bold transition ${
                      wmPosition === cell.pos
                        ? "border-[#1267CC] bg-[#1267CC] text-white shadow-xs"
                        : "border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100"
                    }`}
                  >
                    {cell.label}
                  </button>
                ))}
              </div>
            </div>

            <div>
              <div className="flex justify-between text-xs font-bold text-slate-700 mb-1">
                <span>Độ mờ (Opacity)</span>
                <span>{wmOpacity}%</span>
              </div>
              <input
                type="range"
                min={0}
                max={100}
                value={wmOpacity}
                onChange={(e) => setWmOpacity(Number(e.target.value))}
                className="w-full"
              />
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              <div>
                <label className="block font-bold text-slate-700 mb-1">Tỷ lệ ảnh lớn</label>
                <input
                  type="number"
                  min={1}
                  max={20}
                  step="0.5"
                  value={wmPer}
                  onChange={(e) => setWmPer(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Tỷ lệ ảnh nhỏ</label>
                <input
                  type="number"
                  min={1}
                  max={20}
                  step="0.5"
                  value={wmSmallPer}
                  onChange={(e) => setWmSmallPer(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Min px</label>
                <input
                  type="number"
                  min={10}
                  max={5000}
                  value={wmMin}
                  onChange={(e) => setWmMin(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-1.5"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Max px</label>
                <input
                  type="number"
                  min={10}
                  max={5000}
                  value={wmMax}
                  onChange={(e) => setWmMax(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 px-2.5 py-1.5"
                />
              </div>
            </div>

            <div className="flex justify-end pt-2">
              <button
                type="submit"
                disabled={savingWm}
                className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 text-xs font-bold text-white hover:bg-blue-700"
              >
                {savingWm ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Save className="w-4 h-4" />
                )}
                Lưu cấu hình Watermark
              </button>
            </div>
          </form>

          {/* Live Preview Panel */}
          <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
            <h2 className="text-base font-bold text-slate-900 border-b border-slate-100 pb-3">
              Xem thử Kết quả Đóng dấu Trực tiếp
            </h2>

            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-700">Thư mục ảnh gốc:</span>
              <select
                value={previewBucket}
                onChange={(e) => {
                  setPreviewBucket(e.target.value);
                  setPreviewFilename("");
                }}
                className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs font-semibold"
              >
                <option value="product">product</option>
                <option value="news">news</option>
                <option value="photo">photo</option>
              </select>
            </div>

            <MediaUploadField
              bucket={previewBucket}
              value={previewFilename}
              onChange={setPreviewFilename}
              label="Chọn ảnh mẫu để đóng dấu thử"
            />

            <button
              type="button"
              disabled={loadingPreview}
              onClick={() => void handlePreviewWatermark()}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#071B43] px-4 py-2 text-xs font-bold text-white hover:bg-slate-800"
            >
              {loadingPreview ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Eye className="w-4 h-4" />
              )}
              Kết xuất ảnh Xem thử (PNG)
            </button>

            {previewBlobUrl && (
              <div className="rounded-xl border border-slate-200 bg-slate-100 p-3 flex justify-center">
                <img
                  src={previewBlobUrl}
                  alt="Watermark Preview"
                  className="max-h-80 rounded-lg object-contain"
                />
              </div>
            )}
          </div>
        </div>
      )}

      {/* TAB 3: ELFINDER CONNECTOR EXPLORER */}
      {activeTab === "elfinder" && (
        <div className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <h2 className="text-base font-bold text-slate-900 flex items-center gap-2">
            <FolderOpen className="w-4 h-4 text-[#1267CC]" />
            Cây thư mục elFinder Connector (/api/elfinder)
          </h2>
          {loadingElf ? (
            <Loader2 className="w-6 h-6 animate-spin text-[#1267CC]" />
          ) : (
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 text-xs">
              {elfFiles.map((f) => (
                <div
                  key={String(f.hash)}
                  className="rounded-xl border border-slate-200 p-3 flex items-center gap-2.5"
                >
                  <FolderOpen className="w-4 h-4 text-[#1267CC] shrink-0" />
                  <div className="min-w-0">
                    <p className="font-bold text-slate-800 truncate">{String(f.name)}</p>
                    <p className="text-[11px] text-slate-400">{String(f.mime)}</p>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

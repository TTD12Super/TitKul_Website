import React, { useEffect, useRef, useState } from "react";
import { apiFetch, fetchAuthenticatedBlob, formatBytes, thumbUrl } from "../lib/api";
import { useApp } from "../context/AppContext";
import {
  Upload,
  FolderOpen,
  Trash2,
  Image as ImageIcon,
  FileText,
  Film,
  X,
  ChevronLeft,
  ChevronRight,
  Loader2,
  Check,
} from "lucide-react";

const PRIVATE_BUCKETS = new Set(["user"]);
const IMAGE_EXT_RE = /\.(jpg|jpeg|png|gif|webp)$/i;
const VIDEO_EXT_RE = /\.(mp4|webm|mov)$/i;

export function AuthenticatedImage({
  src,
  bucket,
  filename,
  spec = "240x200x1",
  alt = "",
  className = "",
  onLoad,
}: {
  src?: string;
  bucket?: string;
  filename?: string;
  spec?: string;
  alt?: string;
  className?: string;
  onLoad?: (e: React.SyntheticEvent<HTMLImageElement>) => void;
}) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null);
  const [failed, setFailed] = useState(false);

  const resolvedPath = src || (bucket && filename ? thumbUrl(bucket, filename, spec) : "");
  const needsAuthFetch =
    Boolean(src) || Boolean(bucket && PRIVATE_BUCKETS.has(bucket));

  useEffect(() => {
    setFailed(false);
    if (!resolvedPath || !needsAuthFetch) {
      setBlobUrl(null);
      return;
    }
    let active = true;
    let createdUrl: string | null = null;
    fetchAuthenticatedBlob(resolvedPath)
      .then((blob) => {
        if (!active) return;
        createdUrl = URL.createObjectURL(blob);
        setBlobUrl(createdUrl);
      })
      .catch(() => {
        if (active) setFailed(true);
      });
    return () => {
      active = false;
      if (createdUrl) URL.revokeObjectURL(createdUrl);
    };
  }, [resolvedPath, needsAuthFetch]);

  if (!resolvedPath || failed) {
    return (
      <div
        className={`flex items-center justify-center bg-slate-100 text-slate-400 ${className}`}
      >
        <ImageIcon className="w-5 h-5" />
      </div>
    );
  }

  if (needsAuthFetch) {
    if (!blobUrl) {
      return (
        <div
          className={`flex items-center justify-center bg-slate-100 text-slate-400 animate-pulse ${className}`}
        >
          <Loader2 className="w-4 h-4 animate-spin" />
        </div>
      );
    }
    return (
      <img
        src={blobUrl}
        alt={alt}
        className={className}
        onLoad={onLoad}
        onError={() => setFailed(true)}
      />
    );
  }

  return (
    <img
      src={resolvedPath}
      alt={alt}
      loading="lazy"
      className={className}
      onLoad={onLoad}
      onError={() => setFailed(true)}
    />
  );
}

export function Switch({
  checked,
  onChange,
  disabled = false,
  label,
}: {
  checked: boolean;
  onChange: (next: boolean) => void;
  disabled?: boolean;
  label?: string;
}) {
  return (
    <button
      type="button"
      role="switch"
      aria-checked={checked}
      aria-label={label}
      disabled={disabled}
      onClick={() => !disabled && onChange(!checked)}
      className={`relative inline-flex h-6 w-11 shrink-0 cursor-pointer rounded-full border-2 border-transparent transition-colors duration-200 focus:outline-none focus:ring-2 focus:ring-[#1267CC]/40 disabled:opacity-50 disabled:cursor-not-allowed ${
        checked ? "bg-[#1267CC]" : "bg-slate-300"
      }`}
    >
      <span
        className={`pointer-events-none inline-block h-5 w-5 transform rounded-full bg-white shadow-xs transition duration-200 ${
          checked ? "translate-x-5" : "translate-x-0"
        }`}
      />
    </button>
  );
}

export function Badge({
  children,
  tone = "neutral",
}: {
  children: React.ReactNode;
  tone?: "neutral" | "blue" | "green" | "amber" | "red" | "purple";
}) {
  const styles: Record<string, string> = {
    neutral: "bg-slate-100 text-slate-700 border-slate-200",
    blue: "bg-blue-50 text-[#1267CC] border-blue-200",
    green: "bg-emerald-50 text-emerald-700 border-emerald-200",
    amber: "bg-amber-50 text-amber-800 border-amber-200",
    red: "bg-rose-50 text-rose-700 border-rose-200",
    purple: "bg-violet-50 text-violet-700 border-violet-200",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 whitespace-nowrap shrink-0 rounded-full border px-2.5 py-0.5 text-xs font-semibold ${styles[tone]}`}
    >
      {children}
    </span>
  );
}

export function Modal({
  open,
  onClose,
  title,
  subtitle,
  children,
  maxWidth = "max-w-2xl",
}: {
  open: boolean;
  onClose: () => void;
  title: string;
  subtitle?: string;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-40 flex items-center justify-center bg-slate-950/50 backdrop-blur-xs p-4 overflow-y-auto">
      <div
        className={`bg-white rounded-2xl border border-slate-200 shadow-2xl w-full ${maxWidth} max-h-[90vh] flex flex-col overflow-hidden`}
      >
        <div className="flex items-start justify-between gap-4 border-b border-slate-100 px-6 py-4">
          <div>
            <h3 className="text-lg font-bold text-slate-900">{title}</h3>
            {subtitle && <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          >
            <X className="w-5 h-5" />
          </button>
        </div>
        <div className="p-6 overflow-y-auto flex-1">{children}</div>
      </div>
    </div>
  );
}

export function Pagination({
  page,
  pageSize,
  total,
  onPageChange,
}: {
  page: number;
  pageSize: number;
  total: number;
  onPageChange: (next: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= pageSize && page === 1) return null;
  return (
    <div className="flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 px-5 py-3.5 text-sm text-slate-600">
      <span>
        Hiển thị{" "}
        <strong className="text-slate-900">
          {Math.min(total, (page - 1) * pageSize + 1)}–{Math.min(total, page * pageSize)}
        </strong>{" "}
        / <strong className="text-slate-900">{total}</strong> mục
      </span>
      <div className="flex items-center gap-1.5">
        <button
          type="button"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
        >
          <ChevronLeft className="w-4 h-4" /> Trước
        </button>
        <span className="px-2.5 text-xs font-semibold text-slate-700">
          Trang {page} / {totalPages}
        </span>
        <button
          type="button"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
          className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-40"
        >
          Sau <ChevronRight className="w-4 h-4" />
        </button>
      </div>
    </div>
  );
}

export function MediaUploadField({
  bucket,
  value,
  onChange,
  label = "Hình ảnh đại diện",
  hint,
  accept = "image/*",
  allowLibraryPick = true,
}: {
  bucket: string;
  value: string;
  onChange: (filename: string) => void;
  label?: string;
  hint?: string;
  accept?: string;
  allowLibraryPick?: boolean;
}) {
  const { toast } = useApp();
  const fileRef = useRef<HTMLInputElement | null>(null);
  const [uploading, setUploading] = useState(false);
  const [libraryOpen, setLibraryOpen] = useState(false);
  const [libraryItems, setLibraryItems] = useState<Array<{ filename: string; size: number }>>([]);
  const [loadingLib, setLoadingLib] = useState(false);

  const handleUpload = async (file: File) => {
    setUploading(true);
    try {
      const form = new FormData();
      form.append("bucket", bucket);
      form.append("file", file);
      const res = await apiFetch<{ filename: string }>("/api/media/upload", {
        method: "POST",
        body: form,
      });
      onChange(res.filename);
      toast.success("Đã tải tệp lên thành công");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Tải tệp thất bại");
    } finally {
      setUploading(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  };

  const openLibrary = async () => {
    setLibraryOpen(true);
    setLoadingLib(true);
    try {
      const res = await apiFetch<{ items: Array<{ filename: string; size: number }> }>(
        `/api/media?bucket=${encodeURIComponent(bucket)}&page=1&page_size=48`
      );
      setLibraryItems(res.items || []);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được kho media");
    } finally {
      setLoadingLib(false);
    }
  };

  const isImg = value ? IMAGE_EXT_RE.test(value) : false;
  const isVid = value ? VIDEO_EXT_RE.test(value) : false;

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <label className="block text-sm font-semibold text-slate-800">{label}</label>
        {hint && <span className="text-xs text-slate-500">{hint}</span>}
      </div>

      <div className="flex items-center gap-4 rounded-xl border border-slate-200 bg-slate-50/70 p-3.5">
        <div className="h-20 w-24 shrink-0 overflow-hidden rounded-lg border border-slate-200 bg-white flex items-center justify-center">
          {value ? (
            isImg ? (
              <AuthenticatedImage
                bucket={bucket}
                filename={value}
                spec="240x200x2"
                className="h-full w-full object-contain"
              />
            ) : isVid ? (
              <Film className="w-7 h-7 text-blue-600" />
            ) : (
              <FileText className="w-7 h-7 text-slate-500" />
            )
          ) : (
            <ImageIcon className="w-6 h-6 text-slate-300" />
          )}
        </div>

        <div className="flex-1 min-w-0">
          {value ? (
            <p className="text-xs font-mono text-slate-700 truncate" title={value}>
              upload/{bucket}/{value}
            </p>
          ) : (
            <p className="text-xs text-slate-500">Chưa chọn tệp (thư mục: {bucket})</p>
          )}

          <div className="mt-2.5 flex flex-wrap items-center gap-2">
            <input
              ref={fileRef}
              type="file"
              accept={accept}
              className="hidden"
              onChange={(e) => {
                const f = e.target.files?.[0];
                if (f) void handleUpload(f);
              }}
            />
            <button
              type="button"
              disabled={uploading}
              onClick={() => fileRef.current?.click()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-[#1267CC] px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {uploading ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Upload className="w-3.5 h-3.5" />
              )}
              {uploading ? "Đang tải..." : "Tải tệp lên"}
            </button>

            {allowLibraryPick && (
              <button
                type="button"
                onClick={() => void openLibrary()}
                className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <FolderOpen className="w-3.5 h-3.5" /> Kho Media
              </button>
            )}

            {value && (
              <button
                type="button"
                onClick={() => onChange("")}
                className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 text-xs font-semibold text-rose-700 hover:bg-rose-100"
              >
                <Trash2 className="w-3.5 h-3.5" /> Gỡ
              </button>
            )}
          </div>
        </div>
      </div>

      <Modal
        open={libraryOpen}
        onClose={() => setLibraryOpen(false)}
        title={`Chọn tệp từ thư mục upload/${bucket}`}
        maxWidth="max-w-3xl"
      >
        {loadingLib ? (
          <div className="py-12 flex justify-center text-slate-500">
            <Loader2 className="w-6 h-6 animate-spin" />
          </div>
        ) : libraryItems.length === 0 ? (
          <p className="text-sm text-slate-500 py-8 text-center">
            Thư mục này chưa có tệp nào. Hãy nhấn &ldquo;Tải tệp lên&rdquo;.
          </p>
        ) : (
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
            {libraryItems.map((item) => {
              const selected = item.filename === value;
              const itemIsImg = IMAGE_EXT_RE.test(item.filename);
              return (
                <button
                  key={item.filename}
                  type="button"
                  onClick={() => {
                    onChange(item.filename);
                    setLibraryOpen(false);
                  }}
                  className={`group relative flex flex-col overflow-hidden rounded-xl border text-left transition ${
                    selected
                      ? "border-[#1267CC] ring-2 ring-[#1267CC]/25 bg-blue-50/30"
                      : "border-slate-200 hover:border-blue-300 bg-white"
                  }`}
                >
                  <div className="h-28 w-full bg-slate-100 flex items-center justify-center overflow-hidden">
                    {itemIsImg ? (
                      <AuthenticatedImage
                        bucket={bucket}
                        filename={item.filename}
                        spec="240x200x1"
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <FileText className="w-8 h-8 text-slate-400" />
                    )}
                  </div>
                  <div className="p-2">
                    <p className="text-xs font-medium text-slate-800 truncate">{item.filename}</p>
                    <p className="text-[11px] text-slate-400">{formatBytes(item.size)}</p>
                  </div>
                  {selected && (
                    <span className="absolute top-2 right-2 rounded-full bg-[#1267CC] p-1 text-white shadow-xs">
                      <Check className="w-3 h-3" />
                    </span>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </Modal>
    </div>
  );
}

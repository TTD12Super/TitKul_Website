import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertCircle,
  CheckCircle2,
  Film,
  ImagePlus,
  Loader2,
  Replace,
  RotateCcw,
  Trash2,
  Upload,
  XCircle,
} from "lucide-react";
import { AuthenticatedImage } from "./UiKit";
import { apiFetch } from "../lib/api";
import {
  MAX_LOCAL_VIDEO_BYTES,
  uploadVideoToLocalServer,
} from "../lib/videoMultipart";
import {
  type EditableSocialMediaItem,
  normalizeMediaItems,
  serializeMediaPayload,
} from "./SocialMediaEditor";
import type { SocialTarget } from "../lib/types";

export type SocialAttachmentMode = "images" | "video";
export type VideoChannelKey = "zalo_oa" | "zalo_personal" | "facebook_page" | "tiktok";

export interface EditableVideoCover {
  bucket: string;
  filename: string;
}

export interface EditableVideoItem {
  bucket: string;
  filename: string;
  original_name?: string;
  size_bytes?: number;
  duration_sec?: number | null;
  width?: number | null;
  height?: number | null;
  video_codec?: string | null;
  container?: string | null;
  cover?: EditableVideoCover | null;
}

export interface ChannelVideoPreflightItem {
  platform: VideoChannelKey;
  label: string;
  supported: boolean;
  reason: string;
}

const CHANNEL_LABELS: Record<VideoChannelKey, string> = {
  zalo_oa: "Zalo OA",
  facebook_page: "Facebook Fanpage",
  zalo_personal: "Zalo cá nhân (QR)",
  tiktok: "TikTok",
};

export const ZALO_OA_MAX_VIDEO_BYTES = 50 * 1024 * 1024;
export const ZALO_PERSONAL_MAX_VIDEO_BYTES = 200 * 1024 * 1024;
export const FACEBOOK_MAX_VIDEO_BYTES = MAX_LOCAL_VIDEO_BYTES;

function formatBytesMb(bytes?: number): string {
  if (!bytes || bytes <= 0) return "—";
  if (bytes < 1024 * 1024) return `${Math.max(1, Math.round(bytes / 1024))} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDurationMmSs(seconds?: number | null): string {
  if (!seconds || !Number.isFinite(seconds) || seconds <= 0) return "—";
  const total = Math.max(1, Math.round(seconds));
  const mins = Math.floor(total / 60);
  const secs = total % 60;
  return `${mins}:${secs.toString().padStart(2, "0")}`;
}

export function splitMediaToImagesAndVideo(rawMedia: unknown): {
  mode: SocialAttachmentMode;
  images: EditableSocialMediaItem[];
  video: EditableVideoItem | null;
} {
  if (!Array.isArray(rawMedia)) {
    return { mode: "images", images: [], video: null };
  }
  let videoEntry: Record<string, unknown> | null = null;
  let coverEntry: EditableVideoCover | null = null;
  const imageEntries: unknown[] = [];

  for (const raw of rawMedia) {
    if (!raw || typeof raw !== "object") continue;
    const rec = raw as Record<string, unknown>;
    const bucket = typeof rec.bucket === "string" ? rec.bucket.trim() : "";
    const filename = typeof rec.filename === "string" ? rec.filename.trim() : "";
    if (!bucket || !filename) continue;
    const isVid =
      rec.media_kind === "video" || /\.(mp4|mov|webm)$/i.test(filename);
    if (isVid) {
      if (!videoEntry) videoEntry = rec;
    } else if (rec.role === "video_cover") {
      if (!coverEntry) coverEntry = { bucket, filename };
    } else {
      imageEntries.push(rec);
    }
  }

  if (videoEntry) {
    const fn = String(videoEntry.filename);
    const ext = (fn.split(".").pop() || "").toLowerCase();
    return {
      mode: "video",
      images: [],
      video: {
        bucket: String(videoEntry.bucket),
        filename: fn,
        size_bytes:
          typeof videoEntry.size_bytes === "number" ? videoEntry.size_bytes : undefined,
        duration_sec:
          typeof videoEntry.duration_sec === "number" ? videoEntry.duration_sec : null,
        width: typeof videoEntry.width === "number" ? videoEntry.width : null,
        height: typeof videoEntry.height === "number" ? videoEntry.height : null,
        video_codec:
          typeof videoEntry.video_codec === "string" ? videoEntry.video_codec : null,
        container: ext || null,
        cover: coverEntry,
      },
    };
  }

  return {
    mode: "images",
    images: normalizeMediaItems(imageEntries),
    video: null,
  };
}

export function resolveTargetSplitMedia(
  target: SocialTarget | null | undefined,
  fallbackPostMedia: unknown
): {
  mode: SocialAttachmentMode;
  images: EditableSocialMediaItem[];
  video: EditableVideoItem | null;
} {
  const pPayload = target?.platform_payload;
  if (pPayload && "media" in pPayload && Array.isArray(pPayload.media)) {
    return splitMediaToImagesAndVideo(pPayload.media);
  }
  return splitMediaToImagesAndVideo(fallbackPostMedia);
}

/**
 * Strictly serializes EITHER the Image Gallery OR the Dedicated Video (+ optional Video Cover),
 * guaranteeing Scenario 5.3 (switching between Image mode and Video mode NEVER leaks stale fields!).
 */
export function buildCombinedMediaPayload(
  mode: SocialAttachmentMode,
  images: EditableSocialMediaItem[],
  video: EditableVideoItem | null
): Array<{
  bucket: string;
  filename: string;
  caption?: string;
  alt_text?: string;
  role?: "video_cover";
}> {
  if (mode === "video") {
    if (!video || !video.bucket || !video.filename) {
      return [];
    }
    const out: Array<{
      bucket: string;
      filename: string;
      role?: "video_cover";
    }> = [{ bucket: video.bucket, filename: video.filename }];
    if (video.cover && video.cover.bucket && video.cover.filename) {
      out.push({
        bucket: video.cover.bucket,
        filename: video.cover.filename,
        role: "video_cover",
      });
    }
    return out;
  }
  return serializeMediaPayload(images.filter((m) => m.media_kind === "image"));
}

export function evaluateVideoChannelsPreflight(
  video: EditableVideoItem | null,
  channels: VideoChannelKey[]
): ChannelVideoPreflightItem[] {
  if (!video) return [];
  const ext = (
    video.container ||
    video.filename.split(".").pop() ||
    ""
  ).toLowerCase();
  const codec = (video.video_codec || "").toLowerCase();
  const size = video.size_bytes || 0;

  return channels.map((plat) => {
    const label = CHANNEL_LABELS[plat];
    if (plat === "zalo_oa") {
      if (ext !== "mp4" || (codec && codec !== "h264")) {
        return {
          platform: plat,
          label,
          supported: false,
          reason: "Zalo OA chỉ chấp nhận video định dạng MP4 (codec H.264/AVC).",
        };
      }
      if (size > ZALO_OA_MAX_VIDEO_BYTES) {
        return {
          platform: plat,
          label,
          supported: false,
          reason: `Dung lượng ${formatBytesMb(size)} vượt giới hạn 50 MB của Zalo OA.`,
        };
      }
      if (!video.cover?.filename) {
        return {
          platform: plat,
          label,
          supported: false,
          reason: "Cần chọn 1 Ảnh bìa đại diện (16:9) bên dưới trước khi đăng lên Zalo OA.",
        };
      }
      return {
        platform: plat,
        label,
        supported: true,
        reason: "Hợp lệ — gửi video trực tiếp lên Zalo OA kèm ảnh đại diện 16:9.",
      };
    }

    if (plat === "facebook_page") {
      if (ext !== "mp4" && ext !== "mov") {
        return {
          platform: plat,
          label,
          supported: false,
          reason: "Facebook Fanpage chỉ nhận video thường định dạng MP4 hoặc MOV (không nhận WebM).",
        };
      }
      if (size > FACEBOOK_MAX_VIDEO_BYTES) {
        return {
          platform: plat,
          label,
          supported: false,
          reason: `Dung lượng vượt giới hạn ${Math.round(FACEBOOK_MAX_VIDEO_BYTES / (1024 * 1024))} MB.`,
        };
      }
      return {
        platform: plat,
        label,
        supported: true,
        reason: "Hợp lệ — tải video trực tiếp theo từng phần lên Facebook Fanpage (không qua R2).",
      };
    }

    if (plat === "zalo_personal") {
      if (size > ZALO_PERSONAL_MAX_VIDEO_BYTES) {
        return {
          platform: plat,
          label,
          supported: false,
          reason: `Video ${formatBytesMb(size)} vượt mức 200 MB tối ưu cho tải/chia sẻ QR trên điện thoại.`,
        };
      }
      return {
        platform: plat,
        label,
        supported: true,
        reason: "Hợp lệ — tạo QR để điện thoại xem trước, tải về và tự hoàn tất chia sẻ lên Zalo.",
      };
    }

    if (ext && !["mp4", "mov", "webm"].includes(ext)) {
      return {
        platform: plat,
        label,
        supported: false,
        reason: "TikTok chỉ hỗ trợ định dạng video MP4, MOV hoặc WebM.",
      };
    }
    if (size > MAX_LOCAL_VIDEO_BYTES) {
      return {
        platform: plat,
        label,
        supported: false,
        reason: `Dung lượng vượt giới hạn ${Math.round(MAX_LOCAL_VIDEO_BYTES / (1024 * 1024))} MB của TikTok FILE_UPLOAD.`,
      };
    }
    if (video.duration_sec && video.duration_sec > 600) {
      return {
        platform: plat,
        label,
        supported: false,
        reason: `Thời lượng ${formatDurationMmSs(video.duration_sec)} vượt giới hạn 10 phút (600 giây) của TikTok API.`,
      };
    }
    return {
      platform: plat,
      label,
      supported: true,
      reason: "Hợp lệ — gửi thẳng FILE_UPLOAD từ máy chủ Sota lên TikTok (không cần R2, không cần verified domain).",
    };
  });
}

function probeBrowserVideoMetadata(file: File): Promise<{
  duration_sec: number;
  width: number;
  height: number;
}> {
  return new Promise((resolve, reject) => {
    if (typeof document === "undefined" || typeof URL === "undefined") {
      resolve({ duration_sec: 0, width: 0, height: 0 });
      return;
    }
    const url = URL.createObjectURL(file);
    const el = document.createElement("video");
    el.preload = "metadata";
    el.muted = true;
    const timer = window.setTimeout(() => {
      URL.revokeObjectURL(url);
      // Let backend O(1) binary parser perform authoritative check if browser codec lacks decoder
      resolve({ duration_sec: 0, width: 0, height: 0 });
    }, 4000);

    el.onloadedmetadata = () => {
      window.clearTimeout(timer);
      const dur = Number.isFinite(el.duration) ? el.duration : 0;
      const w = el.videoWidth || 0;
      const h = el.videoHeight || 0;
      URL.revokeObjectURL(url);
      if (dur > 0 && (w <= 0 || h <= 0)) {
        reject(new Error("Tệp chỉ chứa âm thanh, không có khung hình video hợp lệ."));
        return;
      }
      resolve({ duration_sec: dur, width: w, height: h });
    };
    el.onerror = () => {
      window.clearTimeout(timer);
      URL.revokeObjectURL(url);
      // Defer final verdict to backend binary container/codec parser for MOV/HEVC edge cases
      resolve({ duration_sec: 0, width: 0, height: 0 });
    };
    el.src = url;
  });
}

export function useSocialVideo(initial: EditableVideoItem | null = null) {
  const [video, setVideoState] = useState<EditableVideoItem | null>(initial);
  const [progress, setProgress] = useState<number | null>(null);
  const [uploadingCover, setUploadingCover] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [pendingRetryFile, setPendingRetryFile] = useState<File | null>(null);
  const [localBlobUrl, setLocalBlobUrl] = useState<string | null>(null);

  const abortRef = useRef<AbortController | null>(null);
  const blobRef = useRef<string | null>(null);

  const revokeCurrentBlob = useCallback(() => {
    if (blobRef.current) {
      try {
        URL.revokeObjectURL(blobRef.current);
      } catch {
        // ignore
      }
      blobRef.current = null;
    }
    setLocalBlobUrl(null);
  }, []);

  const cancelUpload = useCallback(() => {
    if (abortRef.current) {
      try {
        abortRef.current.abort();
      } catch {
        // ignore
      }
      abortRef.current = null;
    }
    setProgress(null);
  }, []);

  const resetVideo = useCallback(
    (next: EditableVideoItem | null) => {
      cancelUpload();
      revokeCurrentBlob();
      setError(null);
      setPendingRetryFile(null);
      setVideoState(next);
    },
    [cancelUpload, revokeCurrentBlob]
  );

  useEffect(() => {
    return () => {
      cancelUpload();
      if (blobRef.current) {
        try {
          URL.revokeObjectURL(blobRef.current);
        } catch {
          // ignore
        }
      }
    };
  }, [cancelUpload]);

  return {
    video,
    setVideoState,
    resetVideo,
    progress,
    setProgress,
    uploadingCover,
    setUploadingCover,
    error,
    setError,
    pendingRetryFile,
    setPendingRetryFile,
    localBlobUrl,
    setLocalBlobUrl,
    blobRef,
    revokeCurrentBlob,
    abortRef,
    cancelUpload,
    busy: progress !== null || uploadingCover,
  };
}

export interface SocialVideoSectionProps {
  videoEditor: ReturnType<typeof useSocialVideo>;
  mode: SocialAttachmentMode;
  onModeChange: (mode: SocialAttachmentMode) => void;
  hasGalleryImages?: boolean;
  activeChannels: VideoChannelKey[];
  hideImageCoverPicker?: boolean;
  onPreviewSrcChange?: (src: string | null) => void;
  disabled?: boolean;
  lockReason?: string;
}

export function SocialVideoSection({
  videoEditor,
  mode,
  onModeChange,
  hasGalleryImages = false,
  activeChannels,
  hideImageCoverPicker = false,
  onPreviewSrcChange,
  disabled = false,
  lockReason,
}: SocialVideoSectionProps) {
  const {
    video,
    setVideoState,
    resetVideo,
    progress,
    setProgress,
    uploadingCover,
    setUploadingCover,
    error,
    setError,
    pendingRetryFile,
    setPendingRetryFile,
    localBlobUrl,
    setLocalBlobUrl,
    blobRef,
    revokeCurrentBlob,
    abortRef,
    cancelUpload,
  } = videoEditor;

  const videoInputRef = useRef<HTMLInputElement | null>(null);
  const coverInputRef = useRef<HTMLInputElement | null>(null);
  const [dragHover, setDragHover] = useState(false);
  const [serverPreviewUrl, setServerPreviewUrl] = useState<string | null>(null);

  const isLocked = disabled || Boolean(lockReason);
  const isZaloOaSelected = activeChannels.includes("zalo_oa");

  // Fetch signed HTTP Range (206) preview URL when viewing an already-saved video from server disk
  useEffect(() => {
    let cancelled = false;
    if (!video?.filename || localBlobUrl) {
      setServerPreviewUrl(null);
      return;
    }
    apiFetch<{ stream_url: string }>(
      `/api/media/video-preview-url/${encodeURIComponent(video.filename)}`
    )
      .then((res) => {
        if (!cancelled) setServerPreviewUrl(res.stream_url);
      })
      .catch(() => {
        if (!cancelled) setServerPreviewUrl(null);
      });
    return () => {
      cancelled = true;
    };
  }, [video?.filename, localBlobUrl]);

  const startVideoFileUpload = async (file: File) => {
    if (isLocked) return;
    onModeChange("video");
    setError(null);
    setPendingRetryFile(file);

    const ext = "." + (file.name.split(".").pop() || "").toLowerCase();
    if (![".mp4", ".mov", ".webm"].includes(ext)) {
      setError(`${file.name} — Chỉ chấp nhận tệp video .mp4, .mov hoặc .webm.`);
      return;
    }
    if (file.size <= 0) {
      setError(`${file.name} — Tệp video rỗng (0 byte).`);
      return;
    }
    if (file.size > MAX_LOCAL_VIDEO_BYTES) {
      setError(
        `${file.name} — Dung lượng ${formatBytesMb(file.size)} vượt giới hạn tối đa ${Math.round(
          MAX_LOCAL_VIDEO_BYTES / (1024 * 1024)
        )} MB.`
      );
      return;
    }

    try {
      const clientMeta = await probeBrowserVideoMetadata(file);
      cancelUpload();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      setProgress(1);

      const res = await uploadVideoToLocalServer(file, setProgress, ctrl.signal);
      if (ctrl.signal.aborted) return;

      revokeCurrentBlob();
      try {
        const bUrl = URL.createObjectURL(file);
        blobRef.current = bUrl;
        setLocalBlobUrl(bUrl);
      } catch {
        // fallback to server stream URL
      }

      setVideoState((prev) => ({
        bucket: res.bucket,
        filename: res.filename,
        original_name: file.name,
        size_bytes: res.size_bytes || file.size,
        duration_sec: res.duration_sec || clientMeta.duration_sec || null,
        width: res.width || clientMeta.width || null,
        height: res.height || clientMeta.height || null,
        video_codec: res.video_codec || null,
        container: res.container || ext.replace(".", ""),
        cover: prev?.cover || null,
      }));
      setPendingRetryFile(null);
      setError(null);
    } catch (err) {
      if (err instanceof DOMException && err.name === "AbortError") {
        setError("Đã hủy tải video lên máy chủ.");
        setPendingRetryFile(null);
      } else {
        setError(err instanceof Error ? err.message : "Tải video lên máy chủ thất bại.");
      }
    } finally {
      setProgress(null);
      abortRef.current = null;
    }
  };

  const handleUploadCoverImage = async (file: File) => {
    if (isLocked || !video) return;
    if (!file.type.startsWith("image/") && !/\.(jpe?g|png|webp|gif)$/i.test(file.name)) {
      setError("Ảnh bìa video phải là tệp hình ảnh (JPG, PNG, WebP).");
      return;
    }
    setUploadingCover(true);
    setError(null);
    try {
      const fd = new FormData();
      fd.append("bucket", "social");
      if (isZaloOaSelected) {
        fd.append("platform", "zalo_oa");
      }
      fd.append("file", file);
      const res = await apiFetch<{ bucket: string; filename: string }>(
        "/api/media/upload",
        {
          method: "POST",
          body: fd,
        }
      );
      setVideoState((prev) =>
        prev
          ? {
              ...prev,
              cover: { bucket: res.bucket, filename: res.filename },
            }
          : prev
      );
    } catch (err) {
      setError(err instanceof Error ? err.message : "Không tải được ảnh bìa video.");
    } finally {
      setUploadingCover(false);
    }
  };

  const preflightItems = useMemo(
    () => evaluateVideoChannelsPreflight(video, activeChannels),
    [video, activeChannels]
  );

  const previewSrc = localBlobUrl || serverPreviewUrl;
  const shouldHideCoverPicker =
    hideImageCoverPicker ||
    (activeChannels.length === 1 && activeChannels[0] === "tiktok");

  useEffect(() => {
    onPreviewSrcChange?.(previewSrc);
  }, [previewSrc, onPreviewSrcChange]);

  return (
    <section
      aria-label="Mục đăng video riêng biệt"
      data-testid="social-video-section"
      onDragOver={(e) => {
        if (isLocked) return;
        if (Array.from(e.dataTransfer.types || []).includes("Files")) {
          e.preventDefault();
          e.dataTransfer.dropEffect = "copy";
          if (!dragHover) setDragHover(true);
        }
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
          setDragHover(false);
        }
      }}
      onDrop={(e) => {
        if (isLocked) return;
        if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
          e.preventDefault();
          e.stopPropagation();
          setDragHover(false);
          void startVideoFileUpload(e.dataTransfer.files[0]);
        }
      }}
      className={`rounded-xl border-2 border-dashed p-3.5 space-y-3 transition-colors ${
        dragHover
          ? "border-indigo-600 bg-indigo-50/80 ring-2 ring-indigo-500/20"
          : mode === "video"
          ? "border-sky-400 bg-sky-50/40"
          : "border-slate-300 bg-slate-50/50"
      }`}
    >
      {/* Header & Mode Separation Controls */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <div className="flex flex-wrap items-center gap-2">
            <p className="text-xs font-bold text-slate-800 inline-flex items-center gap-1.5">
              <Film className="w-4 h-4 text-[#0284C7]" />
              Video bài đăng (Mục riêng — không dùng Cloudflare R2)
            </p>
            <span
              className={`rounded-full px-2 py-0.5 text-[10px] font-extrabold ${
                mode === "video"
                  ? "bg-[#0284C7] text-white"
                  : "bg-slate-200 text-slate-700"
              }`}
            >
              {mode === "video" ? "Đang bật chế độ đăng Video" : "Tách biệt với mục Hình ảnh"}
            </span>
          </div>
          <p className="text-[11px] text-slate-500 mt-0.5">
            {lockReason
              ? lockReason
              : "Kéo thả hoặc chọn 1 tệp video (.mp4, .mov, .webm). Tệp được tải trực tiếp lên máy chủ Sota theo từng phần và gửi thẳng qua API Zalo OA / Facebook Fanpage."}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {mode === "video" && hasGalleryImages && (
            <button
              type="button"
              disabled={isLocked || progress !== null}
              onClick={() => onModeChange("images")}
              className="rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100"
            >
              Chuyển về đăng Bộ ảnh
            </button>
          )}
          {mode === "images" && video && (
            <button
              type="button"
              disabled={isLocked}
              onClick={() => onModeChange("video")}
              className="rounded-xl border border-sky-300 bg-sky-50 px-3 py-1.5 text-xs font-bold text-[#0284C7] hover:bg-sky-100"
            >
              Dùng lại Video đã chọn
            </button>
          )}

          <input
            ref={videoInputRef}
            type="file"
            accept="video/mp4,video/quicktime,video/webm,.mp4,.mov,.webm"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void startVideoFileUpload(f);
              e.target.value = "";
            }}
          />
          <button
            type="button"
            disabled={isLocked || progress !== null}
            onClick={() => videoInputRef.current?.click()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white border border-slate-300 px-3.5 py-2 text-xs font-bold text-slate-800 hover:bg-slate-100 disabled:opacity-50"
          >
            {video ? (
              <>
                <Replace className="w-3.5 h-3.5 text-[#0284C7]" />
                Thay Video
              </>
            ) : (
              <>
                <Upload className="w-3.5 h-3.5 text-[#0284C7]" />
                Chọn Video
              </>
            )}
          </button>
        </div>
      </div>

      {/* Channel Limits Hint */}
      <p className="text-[11px] text-slate-600 bg-white/80 border border-slate-200 rounded-lg px-2.5 py-1.5">
        Giới hạn theo kênh: <strong>Zalo OA</strong> nhận MP4 (H.264) ≤ 50 MB + 1 Ảnh bìa 16:9 •{" "}
        <strong>Facebook Fanpage</strong> nhận MP4/MOV ≤ 500 MB (video thường, không gồm Reels) •{" "}
        <strong>Zalo cá nhân (QR)</strong> nhận MP4/MOV/WebM ≤ 200 MB.
      </p>

      {/* Active Upload Progress + Cancel */}
      {progress !== null && (
        <div
          role="status"
          className="rounded-xl border border-sky-200 bg-white p-3 space-y-2"
        >
          <div className="flex items-center justify-between gap-2 text-xs">
            <span className="font-bold text-[#0284C7] inline-flex items-center gap-1.5">
              <Loader2 className="w-3.5 h-3.5 animate-spin" />
              Đang tải video trực tiếp lên máy chủ Sota · {progress}%
            </span>
            <button
              type="button"
              onClick={cancelUpload}
              className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-[11px] font-bold text-rose-700 hover:bg-rose-100"
            >
              <XCircle className="w-3.5 h-3.5" />
              Hủy tải
            </button>
          </div>
          <div className="h-2 w-full rounded-full bg-slate-100 overflow-hidden">
            <div
              className="h-full bg-[#0284C7] transition-all"
              style={{ width: `${Math.max(2, Math.min(100, progress))}%` }}
            />
          </div>
        </div>
      )}

      {/* Error + Retry */}
      {error && (
        <div
          role="alert"
          className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800"
        >
          <span className="inline-flex items-center gap-1.5 font-semibold break-words">
            <AlertCircle className="w-4 h-4 text-rose-600 shrink-0" />
            {error}
          </span>
          {pendingRetryFile && progress === null && (
            <button
              type="button"
              onClick={() => void startVideoFileUpload(pendingRetryFile)}
              className="inline-flex items-center gap-1 rounded-lg border border-rose-300 bg-white px-2.5 py-1 text-[11px] font-bold text-rose-700 hover:bg-rose-100"
            >
              <RotateCcw className="w-3 h-3" />
              Thử lại từ phần dở
            </button>
          )}
        </div>
      )}

      {/* Attached Video Preview, Metadata, Cover Picker & Channel Pre-flight */}
      {video && mode === "video" && (
        <div className="rounded-xl border border-slate-200 bg-white p-3 space-y-3">
          <div className="grid grid-cols-1 md:grid-cols-12 gap-3 items-start">
            {/* HTML5 Video Player */}
            <div className="md:col-span-5 rounded-xl overflow-hidden bg-slate-950 aspect-video flex items-center justify-center">
              {previewSrc ? (
                <video
                  key={previewSrc}
                  src={previewSrc}
                  controls
                  playsInline
                  preload="metadata"
                  className="w-full h-full object-contain"
                />
              ) : (
                <div className="text-center text-slate-300 text-xs p-3">
                  <Film className="w-7 h-7 mx-auto mb-1 text-sky-400" />
                  <p className="truncate max-w-[200px]">{video.filename}</p>
                </div>
              )}
            </div>

            {/* Metadata + Actions + Cover Picker */}
            <div className="md:col-span-7 space-y-2.5">
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-xs font-extrabold text-slate-900 truncate">
                    {video.original_name || video.filename}
                  </p>
                  <p className="text-[11px] font-mono text-slate-500 truncate">
                    Mã tệp: {video.filename}
                  </p>
                </div>
                <button
                  type="button"
                  disabled={isLocked || progress !== null}
                  onClick={() => {
                    resetVideo(null);
                    onModeChange("images");
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1 text-[11px] font-bold text-rose-700 hover:bg-rose-100 shrink-0"
                >
                  <Trash2 className="w-3.5 h-3.5" />
                  Xóa video
                </button>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-[11px]">
                <div className="rounded-lg bg-slate-50 border border-slate-200 px-2.5 py-1.5">
                  <span className="text-slate-500 block">Dung lượng</span>
                  <strong className="text-slate-900">{formatBytesMb(video.size_bytes)}</strong>
                </div>
                <div className="rounded-lg bg-slate-50 border border-slate-200 px-2.5 py-1.5">
                  <span className="text-slate-500 block">Thời lượng</span>
                  <strong className="text-slate-900">
                    {formatDurationMmSs(video.duration_sec)}
                  </strong>
                </div>
                <div className="rounded-lg bg-slate-50 border border-slate-200 px-2.5 py-1.5">
                  <span className="text-slate-500 block">Độ phân giải</span>
                  <strong className="text-slate-900">
                    {video.width && video.height ? `${video.width}×${video.height}` : "—"}
                  </strong>
                </div>
                <div className="rounded-lg bg-slate-50 border border-slate-200 px-2.5 py-1.5">
                  <span className="text-slate-500 block">Định dạng / Codec</span>
                  <strong className="text-slate-900 uppercase">
                    {video.container || video.filename.split(".").pop()}
                    {video.video_codec ? ` · ${video.video_codec}` : ""}
                  </strong>
                </div>
              </div>

              {/* Cover / Thumbnail Picker for Video (hidden on TikTok which uses video_cover_timestamp_ms) */}
              {!shouldHideCoverPicker && (
              <div className="rounded-xl border border-slate-200 bg-slate-50/80 p-2.5 flex flex-wrap items-center justify-between gap-2.5">
                <div className="flex items-center gap-2.5 min-w-0">
                  {video.cover ? (
                    <AuthenticatedImage
                      bucket={video.cover.bucket}
                      filename={video.cover.filename}
                      spec="160x90x1"
                      className="w-16 h-10 rounded-lg object-cover border border-slate-300 shrink-0"
                    />
                  ) : (
                    <div className="w-16 h-10 rounded-lg border border-dashed border-slate-300 bg-white flex items-center justify-center text-slate-400 shrink-0">
                      <ImagePlus className="w-4 h-4" />
                    </div>
                  )}
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-slate-800">
                      Ảnh bìa đại diện Video{" "}
                      {isZaloOaSelected ? (
                        <span className="text-rose-600">(Bắt buộc 16:9 cho Zalo OA *)</span>
                      ) : (
                        <span className="text-slate-500 font-normal">(Tùy chọn)</span>
                      )}
                    </p>
                    <p className="text-[11px] text-slate-500 truncate">
                      {video.cover
                        ? `Đã gắn bìa: ${video.cover.filename}`
                        : isZaloOaSelected
                        ? "Chọn 1 ảnh bìa (tự động căn chuẩn 16:9 cho bài video Zalo OA)."
                        : "Có thể gắn ảnh thu nhỏ tùy chỉnh cho video Facebook Fanpage."}
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-1.5">
                  <input
                    ref={coverInputRef}
                    type="file"
                    accept="image/jpeg,image/png,image/webp"
                    className="hidden"
                    onChange={(e) => {
                      const cf = e.target.files?.[0];
                      if (cf) void handleUploadCoverImage(cf);
                      e.target.value = "";
                    }}
                  />
                  <button
                    type="button"
                    disabled={isLocked || uploadingCover}
                    onClick={() => coverInputRef.current?.click()}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
                  >
                    {uploadingCover ? (
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                    ) : (
                      <ImagePlus className="w-3.5 h-3.5 text-[#0284C7]" />
                    )}
                    {video.cover ? "Đổi ảnh bìa" : "Chọn ảnh bìa"}
                  </button>
                  {video.cover && (
                    <button
                      type="button"
                      disabled={isLocked || uploadingCover}
                      onClick={() =>
                        setVideoState((prev) => (prev ? { ...prev, cover: null } : prev))
                      }
                      className="rounded-lg border border-rose-200 bg-rose-50 px-2 py-1.5 text-xs font-bold text-rose-700 hover:bg-rose-100"
                    >
                      Gỡ bìa
                    </button>
                  )}
                </div>
              </div>
              )}
            </div>
          </div>

          {/* Per-channel Pre-flight Readiness Check */}
          {preflightItems.length > 0 && (
            <div className="border-t border-slate-100 pt-2.5 space-y-1.5">
              <p className="text-[11px] font-bold text-slate-700">
                Kiểm tra tương thích video theo kênh đã chọn:
              </p>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-1.5">
                {preflightItems.map((pf) => (
                  <div
                    key={pf.platform}
                    className={`flex items-start gap-1.5 rounded-lg border px-2.5 py-1.5 text-[11px] ${
                      pf.supported
                        ? "border-emerald-200 bg-emerald-50/60 text-emerald-900"
                        : "border-rose-200 bg-rose-50 text-rose-900"
                    }`}
                  >
                    {pf.supported ? (
                      <CheckCircle2 className="w-3.5 h-3.5 text-emerald-600 shrink-0 mt-0.5" />
                    ) : (
                      <AlertCircle className="w-3.5 h-3.5 text-rose-600 shrink-0 mt-0.5" />
                    )}
                    <span>
                      <strong>{pf.label}:</strong> {pf.reason}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </section>
  );
}

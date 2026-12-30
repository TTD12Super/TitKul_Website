import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type KeyboardEvent,
  type SetStateAction,
} from "react";
import {
  AlertCircle,
  ArrowLeft,
  ArrowRight,
  Film,
  GripVertical,
  Loader2,
  Replace,
  Star,
  Trash2,
  Upload,
} from "lucide-react";
import { AuthenticatedImage } from "./UiKit";
import { apiFetch } from "../lib/api";
import type { SocialTarget } from "../lib/types";

export interface EditableSocialMediaItem {
  bucket: string;
  filename: string;
  media_kind: "image" | "video";
  caption?: string | null;
  alt_text?: string | null;
}

export interface MediaUploadSlot {
  id: string;
  item?: EditableSocialMediaItem;
  caption: string;
  uploadingFileName?: string;
  previewUrl?: string;
  error?: string;
}

export const DEFAULT_MAX_MEDIA_SLOTS = 10;
export const TIKTOK_MAX_MEDIA_SLOTS = 35;
const SLOT_DND_MIME = "application/x-sota-media-slot";
const IMAGE_EXT_RE = /\.(jpe?g|png|webp|gif)$/i;
const VIDEO_EXT_RE = /\.(mp4|mov|webm)$/i;

function makeSlotId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  return `slot_${Date.now()}_${Math.random().toString(36).slice(2, 10)}`;
}

export function normalizeMediaItems(
  raw: unknown,
  maxItems: number = TIKTOK_MAX_MEDIA_SLOTS
): EditableSocialMediaItem[] {
  if (!Array.isArray(raw)) return [];
  const cap = Math.max(1, Math.min(TIKTOK_MAX_MEDIA_SLOTS, Math.trunc(maxItems)));
  const out: EditableSocialMediaItem[] = [];
  const seen = new Set<string>();
  for (const entry of raw) {
    if (!entry || typeof entry !== "object") continue;
    const rec = entry as Record<string, unknown>;
    const bucket = typeof rec.bucket === "string" ? rec.bucket.trim() : "";
    const filename = typeof rec.filename === "string" ? rec.filename.trim() : "";
    if (!bucket || !filename) continue;
    const key = `${bucket}/${filename}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const kind: "image" | "video" =
      rec.media_kind === "video" || VIDEO_EXT_RE.test(filename) ? "video" : "image";
    const caption =
      typeof rec.caption === "string" && rec.caption.trim()
        ? rec.caption.trim().slice(0, 300)
        : null;
    const alt_text =
      typeof rec.alt_text === "string" && rec.alt_text.trim()
        ? rec.alt_text.trim().slice(0, 300)
        : null;
    out.push({ bucket, filename, media_kind: kind, caption, alt_text });
  }
  return out.slice(0, cap);
}

export function resolveTargetMediaItems(
  target: SocialTarget | null | undefined,
  fallbackPostMedia: unknown,
  maxItems: number = TIKTOK_MAX_MEDIA_SLOTS
): EditableSocialMediaItem[] {
  const pPayload = target?.platform_payload;
  if (pPayload && "media" in pPayload && Array.isArray(pPayload.media)) {
    return normalizeMediaItems(pPayload.media, maxItems);
  }
  return normalizeMediaItems(fallbackPostMedia, maxItems);
}

export function serializeMediaPayload(
  items: EditableSocialMediaItem[],
  maxItems: number = TIKTOK_MAX_MEDIA_SLOTS
): Array<{
  bucket: string;
  filename: string;
  caption?: string;
  alt_text?: string;
}> {
  const cap = Math.max(1, Math.min(TIKTOK_MAX_MEDIA_SLOTS, Math.trunc(maxItems)));
  const seen = new Set<string>();
  const out: Array<{
    bucket: string;
    filename: string;
    caption?: string;
    alt_text?: string;
  }> = [];
  for (const m of items) {
    const bucket = (m.bucket || "").trim();
    const filename = (m.filename || "").trim();
    if (!bucket || !filename) continue;
    const key = `${bucket}/${filename}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const cleanCap = typeof m.caption === "string" ? m.caption.trim().slice(0, 300) : "";
    const cleanAlt = typeof m.alt_text === "string" ? m.alt_text.trim().slice(0, 300) : "";
    out.push({
      bucket,
      filename,
      ...(cleanCap ? { caption: cleanCap } : {}),
      ...(cleanAlt ? { alt_text: cleanAlt } : {}),
    });
  }
  return out.slice(0, cap);
}

function deriveReadyItems(slots: MediaUploadSlot[]): EditableSocialMediaItem[] {
  const seen = new Set<string>();
  const out: EditableSocialMediaItem[] = [];
  for (const s of slots) {
    if (!s.item) continue;
    const key = `${s.item.bucket}/${s.item.filename}`;
    if (seen.has(key)) continue;
    seen.add(key);
    const cleanCap = s.caption.trim().slice(0, 300);
    out.push({
      ...s.item,
      caption: cleanCap || null,
    });
  }
  return out;
}

export function useSocialMedia(initial: EditableSocialMediaItem[] = []) {
  const [slots, setSlots] = useState<MediaUploadSlot[]>(() =>
    normalizeMediaItems(initial).map((item) => ({
      id: makeSlotId(),
      item,
      caption: item.caption || "",
    }))
  );
  const controllersRef = useRef<Map<string, AbortController>>(new Map());
  const previewsRef = useRef<Set<string>>(new Set());
  const epochRef = useRef<number>(0);

  const registerPreviewUrl = useCallback((url?: string) => {
    if (url) previewsRef.current.add(url);
  }, []);

  const revokePreviewUrl = useCallback((url?: string) => {
    if (url && previewsRef.current.has(url)) {
      previewsRef.current.delete(url);
      try {
        URL.revokeObjectURL(url);
      } catch {
        // ignore URL revoke failure
      }
    }
  }, []);

  const abortSlotUpload = useCallback((slotId: string) => {
    const ctrl = controllersRef.current.get(slotId);
    if (ctrl) {
      controllersRef.current.delete(slotId);
      try {
        ctrl.abort();
      } catch {
        // ignore abort error
      }
    }
  }, []);

  const abortAllUploads = useCallback(() => {
    epochRef.current += 1;
    for (const ctrl of controllersRef.current.values()) {
      try {
        ctrl.abort();
      } catch {
        // ignore
      }
    }
    controllersRef.current.clear();
    for (const url of previewsRef.current.values()) {
      try {
        URL.revokeObjectURL(url);
      } catch {
        // ignore
      }
    }
    previewsRef.current.clear();
  }, []);

  useEffect(() => {
    return () => {
      abortAllUploads();
    };
  }, [abortAllUploads]);

  const items = useMemo(() => deriveReadyItems(slots), [slots]);
  const busy = useMemo(() => slots.some((s) => Boolean(s.uploadingFileName)), [slots]);
  const failedSlotsCount = useMemo(
    () => slots.filter((s) => Boolean(s.error && !s.item)).length,
    [slots]
  );

  const reset = useCallback(
    (nextValue: SetStateAction<EditableSocialMediaItem[]>) => {
      if (typeof nextValue === "function") {
        setSlots((prev) => {
          const currentReady = deriveReadyItems(prev);
          const computed = normalizeMediaItems(nextValue(currentReady));
          const inFlight = prev.filter((s) => Boolean(s.uploadingFileName && !s.item));
          const byKey = new Map<string, MediaUploadSlot>();
          for (const s of prev) {
            if (s.item) {
              byKey.set(`${s.item.bucket}/${s.item.filename}`, s);
            }
          }
          const rebuiltReady: MediaUploadSlot[] = computed.map((item) => {
            const existing = byKey.get(`${item.bucket}/${item.filename}`);
            return {
              id: existing?.id || makeSlotId(),
              item,
              caption:
                item.caption !== undefined
                  ? item.caption || ""
                  : existing?.caption || "",
            };
          });
          return [...rebuiltReady, ...inFlight].slice(0, TIKTOK_MAX_MEDIA_SLOTS);
        });
        return;
      }
      abortAllUploads();
      const normalized = normalizeMediaItems(nextValue, TIKTOK_MAX_MEDIA_SLOTS);
      setSlots(
        normalized.map((item) => ({
          id: makeSlotId(),
          item,
          caption: item.caption || "",
        }))
      );
    },
    [abortAllUploads]
  );

  return {
    slots,
    setSlots,
    items,
    reset,
    busy,
    failedSlotsCount,
    epochRef,
    controllersRef,
    registerPreviewUrl,
    revokePreviewUrl,
    abortSlotUpload,
    abortAllUploads,
  };
}

export interface SocialMediaEditorProps {
  editor: ReturnType<typeof useSocialMedia>;
  title?: string;
  platform?: string;
  isZaloOa?: boolean;
  isFacebookPage?: boolean;
  isTikTok?: boolean;
  maxSlots?: number;
  photoCoverIndex?: number;
  onPhotoCoverIndexChange?: (nextIndex: number) => void;
  hidePerSlotCaption?: boolean;
  allowVideo?: boolean;
  disabled?: boolean;
  lockReason?: string;
  warningBanner?: string;
}

export function SocialMediaEditor({
  editor,
  title,
  platform,
  isZaloOa = false,
  isFacebookPage = false,
  isTikTok = false,
  maxSlots,
  photoCoverIndex = 0,
  onPhotoCoverIndexChange,
  hidePerSlotCaption = false,
  allowVideo = false,
  disabled = false,
  lockReason,
  warningBanner,
}: SocialMediaEditorProps) {
  const {
    slots,
    setSlots,
    epochRef,
    controllersRef,
    registerPreviewUrl,
    revokePreviewUrl,
    abortSlotUpload,
  } = editor;

  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const replaceTargetSlotRef = useRef<string | null>(null);
  const cardRefs = useRef<Map<string, HTMLDivElement>>(new Map());

  const [draggingSlotId, setDraggingSlotId] = useState<string | null>(null);
  const [dropTargetSlotId, setDropTargetSlotId] = useState<string | null>(null);
  const [externalFileHover, setExternalFileHover] = useState(false);
  const [batchErrors, setBatchErrors] = useState<string[]>([]);

  const isLocked = disabled || Boolean(lockReason);
  const effectiveMaxSlots =
    maxSlots ??
    (isTikTok || platform === "tiktok"
      ? TIKTOK_MAX_MEDIA_SLOTS
      : DEFAULT_MAX_MEDIA_SLOTS);
  const imageSlotCount = slots.filter((s) => s.item?.media_kind !== "video").length;
  const safeTikTokCoverIdx =
    slots.length > 0
      ? Math.max(0, Math.min(slots.length - 1, photoCoverIndex))
      : 0;

  const openFilePicker = (replaceSlotId?: string) => {
    if (isLocked) return;
    replaceTargetSlotRef.current = replaceSlotId || null;
    if (!fileInputRef.current) return;
    fileInputRef.current.multiple = !replaceSlotId;
    fileInputRef.current.value = "";
    fileInputRef.current.click();
  };

  const runSlotUpload = async (
    slotId: string,
    file: File,
    startedEpoch: number,
    previewUrl?: string
  ) => {
    const controller = new AbortController();
    controllersRef.current.set(slotId, controller);
    try {
      const fd = new FormData();
      fd.append("bucket", "social");
      if (platform) {
        fd.append("platform", platform);
      }
      fd.append("file", file);

      const res = await apiFetch<{
        bucket: string;
        filename: string;
        storage?: "local" | "r2";
      }>("/api/media/upload", {
        method: "POST",
        body: fd,
        signal: controller.signal,
      });

      if (controller.signal.aborted || epochRef.current !== startedEpoch) {
        return;
      }

      const uploadedKind: "image" | "video" = VIDEO_EXT_RE.test(res.filename)
        ? "video"
        : "image";
      const uploadedKey = `${res.bucket}/${res.filename}`;

      setSlots((prev) => {
        // Late upload after user deleted this slot MUST NOT resurrect the deleted slot (Scenario 5.1)
        if (!prev.some((s) => s.id === slotId)) {
          return prev;
        }
        // Prevent duplicate image if the exact same server file already occupies another slot
        const duplicateElsewhere = prev.some(
          (s) =>
            s.id !== slotId &&
            s.item &&
            `${s.item.bucket}/${s.item.filename}` === uploadedKey
        );
        if (duplicateElsewhere) {
          return prev.map((s) =>
            s.id === slotId
              ? {
                  ...s,
                  uploadingFileName: undefined,
                  previewUrl: undefined,
                  error: `${file.name} — ảnh này đã có trong danh sách đính kèm.`,
                }
              : s
          );
        }
        return prev.map((s) =>
          s.id === slotId
            ? {
                ...s,
                item: {
                  bucket: res.bucket,
                  filename: res.filename,
                  media_kind: uploadedKind,
                  caption: s.caption.trim() || null,
                  alt_text: s.item?.alt_text || null,
                },
                uploadingFileName: undefined,
                previewUrl: undefined,
                error: undefined,
              }
            : s
        );
      });
    } catch (err) {
      if (
        controller.signal.aborted ||
        epochRef.current !== startedEpoch ||
        (err instanceof DOMException && err.name === "AbortError")
      ) {
        return;
      }
      const errMsg = `${file.name}: ${
        err instanceof Error ? err.message : "Tải tệp lên thất bại"
      }`;
      setSlots((prev) => {
        if (!prev.some((s) => s.id === slotId)) {
          return prev;
        }
        return prev.map((s) =>
          s.id === slotId
            ? {
                ...s,
                uploadingFileName: undefined,
                previewUrl: undefined,
                error: errMsg,
              }
            : s
        );
      });
    } finally {
      if (controllersRef.current.get(slotId) === controller) {
        controllersRef.current.delete(slotId);
      }
      revokePreviewUrl(previewUrl);
    }
  };

  const enqueueFiles = (fileList: FileList | File[], replaceSlotId?: string | null) => {
    if (isLocked) return;
    const incoming = Array.from(fileList || []);
    if (incoming.length === 0) return;

    const validationErrors: string[] = [];
    const targetExisting = replaceSlotId
      ? slots.find((s) => s.id === replaceSlotId)
      : undefined;
    if (replaceSlotId && !targetExisting) return;

    const availableCapacity = replaceSlotId
      ? 1
      : Math.max(0, effectiveMaxSlots - slots.length);

    if (!replaceSlotId && availableCapacity === 0) {
      setBatchErrors([`Mỗi bài tối đa ${effectiveMaxSlots} ảnh. Hãy xóa hoặc bấm Thay ảnh trên thẻ cần đổi.`]);
      return;
    }

    const toStart: Array<{ slotId: string; file: File; previewUrl?: string }> = [];
    const newSlotsToAppend: MediaUploadSlot[] = [];

    for (const file of incoming) {
      const isImage =
        file.type.startsWith("image/") || (!file.type && IMAGE_EXT_RE.test(file.name));
      const isVideo =
        allowVideo &&
        (/^video\/(mp4|quicktime|webm)$/i.test(file.type) ||
          (!file.type && VIDEO_EXT_RE.test(file.name)));

      if (!isImage && !isVideo) {
        validationErrors.push(
          `${file.name} — Định dạng không hợp lệ (chỉ nhận ảnh JPG, PNG, WebP, GIF${
            allowVideo ? " hoặc video MP4/MOV/WebM" : "; video đăng ở mục Video riêng bên dưới"
          }).`
        );
        if (replaceSlotId) break;
        continue;
      }

      if (file.size <= 0) {
        validationErrors.push(`${file.name} — Tệp rỗng (0 byte).`);
        if (replaceSlotId) break;
        continue;
      }

      if (!replaceSlotId && newSlotsToAppend.length >= availableCapacity) {
        validationErrors.push(
          `${file.name} — Vượt giới hạn tối đa ${effectiveMaxSlots} tệp cho kênh này.`
        );
        continue;
      }

      let previewUrl: string | undefined;
      if (isImage && typeof URL !== "undefined" && typeof URL.createObjectURL === "function") {
        try {
          previewUrl = URL.createObjectURL(file);
          registerPreviewUrl(previewUrl);
        } catch {
          previewUrl = undefined;
        }
      }

      if (replaceSlotId && targetExisting) {
        abortSlotUpload(replaceSlotId);
        revokePreviewUrl(targetExisting.previewUrl);
        setSlots((prev) =>
          prev.map((s) =>
            s.id === replaceSlotId
              ? {
                  ...s,
                  uploadingFileName: file.name,
                  previewUrl,
                  error: undefined,
                }
              : s
          )
        );
        toStart.push({ slotId: replaceSlotId, file, previewUrl });
        break;
      } else {
        const slotId = makeSlotId();
        newSlotsToAppend.push({
          id: slotId,
          caption: "",
          uploadingFileName: file.name,
          previewUrl,
        });
        toStart.push({ slotId, file, previewUrl });
      }
    }

    setBatchErrors(validationErrors);

    if (newSlotsToAppend.length > 0) {
      setSlots((prev) => [...prev, ...newSlotsToAppend].slice(0, effectiveMaxSlots));
    }

    const startedEpoch = epochRef.current;
    for (const task of toStart) {
      void runSlotUpload(task.slotId, task.file, startedEpoch, task.previewUrl);
    }
  };

  const moveSlot = (slotId: string, targetIndex: number, keepFocus = false) => {
    if (isLocked) return;
    const fromIndex = slots.findIndex((s) => s.id === slotId);
    if (
      fromIndex < 0 ||
      fromIndex === targetIndex ||
      targetIndex < 0 ||
      targetIndex >= slots.length
    ) {
      return;
    }
    if (onPhotoCoverIndexChange) {
      const curCov = safeTikTokCoverIdx;
      if (curCov === fromIndex) {
        onPhotoCoverIndexChange(targetIndex);
      } else if (fromIndex < curCov && targetIndex >= curCov) {
        onPhotoCoverIndexChange(curCov - 1);
      } else if (fromIndex > curCov && targetIndex <= curCov) {
        onPhotoCoverIndexChange(curCov + 1);
      }
    }
    setSlots((prev) => {
      const fIdx = prev.findIndex((s) => s.id === slotId);
      if (fIdx < 0 || fIdx === targetIndex || targetIndex < 0 || targetIndex >= prev.length) {
        return prev;
      }
      const next = [...prev];
      const [moved] = next.splice(fIdx, 1);
      next.splice(targetIndex, 0, moved);
      return next;
    });
    if (keepFocus) {
      requestAnimationFrame(() => {
        cardRefs.current.get(slotId)?.focus();
      });
    }
  };

  const removeSlot = (slotId: string) => {
    if (isLocked) return;
    const removedIndex = slots.findIndex((s) => s.id === slotId);
    if (removedIndex >= 0 && onPhotoCoverIndexChange) {
      const nextLen = Math.max(0, slots.length - 1);
      const curCov = safeTikTokCoverIdx;
      if (nextLen === 0) {
        onPhotoCoverIndexChange(0);
      } else if (removedIndex < curCov) {
        onPhotoCoverIndexChange(Math.max(0, curCov - 1));
      } else if (curCov >= nextLen) {
        onPhotoCoverIndexChange(nextLen - 1);
      }
    }
    abortSlotUpload(slotId);
    setSlots((prev) => {
      const found = prev.find((s) => s.id === slotId);
      if (found?.previewUrl) {
        revokePreviewUrl(found.previewUrl);
      }
      return prev.filter((s) => s.id !== slotId);
    });
  };

  const updateSlotCaption = (slotId: string, nextCaption: string) => {
    if (isLocked) return;
    const capped = nextCaption.slice(0, 300);
    setSlots((prev) =>
      prev.map((s) =>
        s.id === slotId
          ? {
              ...s,
              caption: capped,
              item: s.item ? { ...s.item, caption: capped.trim() || null } : undefined,
            }
          : s
      )
    );
  };

  const handleCardKeyDown = (e: KeyboardEvent<HTMLDivElement>, slotId: string, index: number) => {
    if (isLocked) return;
    const targetTag = (e.target as HTMLElement | null)?.tagName;
    if (targetTag === "INPUT" || targetTag === "TEXTAREA" || targetTag === "BUTTON") {
      return;
    }
    if (e.key === "ArrowLeft" || e.key === "ArrowUp") {
      e.preventDefault();
      moveSlot(slotId, index - 1, true);
    } else if (e.key === "ArrowRight" || e.key === "ArrowDown") {
      e.preventDefault();
      moveSlot(slotId, index + 1, true);
    } else if (e.key === "Delete" || e.key === "Backspace") {
      e.preventDefault();
      removeSlot(slotId);
    }
  };

  const isExternalFileDrag = (types: readonly string[] | DOMStringList): boolean => {
    const arr = Array.from(types || []);
    return arr.includes("Files") && !arr.includes(SLOT_DND_MIME) && !draggingSlotId;
  };

  const resolvedTitle =
    title ||
    (isZaloOa
      ? `Ảnh bìa & Ảnh thân bài Zalo OA (${slots.length}/${effectiveMaxSlots})`
      : isTikTok
      ? `Bộ Ảnh trượt TikTok Photo (${slots.length}/${effectiveMaxSlots} ảnh)`
      : `Hình ảnh đính kèm (${slots.length}/${effectiveMaxSlots})`);

  return (
    <section
      aria-label="Khu vực đính kèm và sắp xếp hình ảnh"
      data-testid="social-media-editor"
      onDragOver={(e) => {
        if (isLocked) return;
        if (isExternalFileDrag(e.dataTransfer.types)) {
          e.preventDefault();
          e.dataTransfer.dropEffect = "copy";
          if (!externalFileHover) setExternalFileHover(true);
        }
      }}
      onDragLeave={(e) => {
        if (!e.currentTarget.contains(e.relatedTarget as Node | null)) {
          setExternalFileHover(false);
        }
      }}
      onDrop={(e) => {
        if (isLocked) return;
        if (isExternalFileDrag(e.dataTransfer.types) && e.dataTransfer.files.length > 0) {
          e.preventDefault();
          e.stopPropagation();
          setExternalFileHover(false);
          setDraggingSlotId(null);
          setDropTargetSlotId(null);
          enqueueFiles(e.dataTransfer.files, null);
        } else {
          setExternalFileHover(false);
        }
      }}
      className={`rounded-xl border-2 border-dashed p-3.5 space-y-3 transition-colors ${
        externalFileHover
          ? "border-[#0284C7] bg-sky-50/90 ring-2 ring-sky-500/20"
          : isLocked
          ? "border-slate-200 bg-slate-100/70"
          : "border-slate-300 bg-slate-50/70"
      }`}
    >
      {/* Header & File Picker Button */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <p className="text-xs font-bold text-slate-800">{resolvedTitle}</p>
          <p className="text-[11px] text-slate-500 mt-0.5">
            {lockReason
              ? lockReason
              : externalFileHover
              ? "Thả tệp ảnh vào đây để tải lên và giữ đúng thứ tự đã chọn..."
              : "Kéo thả một hoặc nhiều ảnh từ máy tính vào khung này, hoặc kéo thẻ / bấm ← → / phím mũi tên để đổi vị trí."}
          </p>
        </div>

        <div>
          <input
            ref={fileInputRef}
            type="file"
            multiple
            accept={
              allowVideo
                ? "image/jpeg,image/png,image/webp,image/gif,video/mp4,video/quicktime,video/webm"
                : "image/jpeg,image/png,image/webp,image/gif"
            }
            className="hidden"
            onChange={(e) => {
              const targetSlot = replaceTargetSlotRef.current;
              replaceTargetSlotRef.current = null;
              if (e.target.files && e.target.files.length > 0) {
                enqueueFiles(e.target.files, targetSlot);
              }
              e.target.value = "";
            }}
          />
          <button
            type="button"
            disabled={isLocked || slots.length >= effectiveMaxSlots}
            onClick={() => openFilePicker()}
            className="inline-flex items-center gap-1.5 rounded-xl bg-white border border-slate-300 px-3.5 py-2 text-xs font-bold text-slate-800 hover:bg-slate-100 disabled:opacity-50"
          >
            <Upload className="w-3.5 h-3.5 text-[#1267CC]" />
            {allowVideo ? "Chọn Ảnh / Video" : "Chọn Hình ảnh"}
          </button>
        </div>
      </div>

      {/* Platform / Lock / API Limitation Notes */}
      {slots.length > effectiveMaxSlots && (
        <div
          role="alert"
          className="flex items-start gap-2 rounded-xl border border-rose-300 bg-rose-50 px-3 py-2 text-xs text-rose-900"
        >
          <AlertCircle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
          <span>
            Bài viết hiện có <strong>{slots.length}</strong> ảnh (vượt giới hạn tối đa{" "}
            <strong>{effectiveMaxSlots}</strong> ảnh của kênh này). Vui lòng xóa bớt còn tối đa{" "}
            {effectiveMaxSlots} ảnh trước khi lưu hoặc đăng trên kênh này.
          </span>
        </div>
      )}

      {warningBanner && (
        <div
          role="status"
          className="flex items-start gap-2 rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-900"
        >
          <AlertCircle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
          <span>{warningBanner}</span>
        </div>
      )}

      {isZaloOa && imageSlotCount > 0 && (
        <p className="text-[11px] font-semibold text-sky-800 bg-sky-50 border border-sky-200 rounded-lg px-2.5 py-1.5">
          Zalo OA: Ảnh ở vị trí <strong>#1</strong> luôn được dùng làm <strong>Ảnh bìa (16:9)</strong>; các ảnh từ{" "}
          <strong>#2</strong> trở đi nằm trong thân bài viết theo đúng thứ tự và chú thích riêng của từng ảnh.
        </p>
      )}

      {isFacebookPage && imageSlotCount >= 2 && (
        <p className="text-[11px] text-indigo-800 bg-indigo-50/70 border border-indigo-200 rounded-lg px-2.5 py-1.5">
          Facebook Fanpage: Sota gửi album ảnh theo đúng thứ tự <strong>#1 → #{imageSlotCount}</strong> (ảnh #1 là ảnh chính đầu tiên; khung lưới hiển thị thực tế trên bảng tin do Facebook tự căn theo tỷ lệ khung hình của ảnh #1).
        </p>
      )}

      {/* Batch validation messages (per-file reject reason) */}
      {batchErrors.length > 0 && (
        <div
          role="alert"
          className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800 space-y-1"
        >
          <div className="flex items-center justify-between gap-2">
            <span className="font-bold">Một số tệp không thể thêm:</span>
            <button
              type="button"
              onClick={() => setBatchErrors([])}
              className="text-[11px] font-semibold text-rose-700 hover:underline"
            >
              Ẩn thông báo
            </button>
          </div>
          {batchErrors.map((msg, idx) => (
            <p key={idx} className="break-words">
              • {msg}
            </p>
          ))}
        </div>
      )}

      {/* Ordered Slot Grid */}
      {slots.length > 0 && (
        <div
          aria-live="polite"
          className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3"
        >
          {slots.map((slot, idx) => {
            const isDraggingThis = draggingSlotId === slot.id;
            const isDropTarget =
              Boolean(draggingSlotId) &&
              draggingSlotId !== slot.id &&
              dropTargetSlotId === slot.id;
            const isCoverSlot =
              isZaloOa && idx === 0 && slot.item?.media_kind !== "video";
            const isTikTokCoverSlot =
              isTikTok && idx === safeTikTokCoverIdx && slot.item?.media_kind !== "video";

            return (
              <div
                key={slot.id}
                ref={(el) => {
                  if (el) cardRefs.current.set(slot.id, el);
                  else cardRefs.current.delete(slot.id);
                }}
                tabIndex={isLocked ? -1 : 0}
                data-testid={`media-slot-${idx}`}
                data-slot-filename={slot.item?.filename || ""}
                aria-label={`Ảnh vị trí số ${idx + 1}${
                  isCoverSlot ? " (Ảnh bìa Zalo OA)" : ""
                }. Dùng phím mũi tên trái hoặc phải để đổi vị trí.`}
                draggable={!isLocked}
                onKeyDown={(e) => handleCardKeyDown(e, slot.id, idx)}
                onDragStart={(e) => {
                  if (isLocked) return;
                  const targetTag = (e.target as HTMLElement | null)?.tagName;
                  if (targetTag === "INPUT" || targetTag === "TEXTAREA") {
                    e.preventDefault();
                    return;
                  }
                  setDraggingSlotId(slot.id);
                  setDropTargetSlotId(null);
                  e.dataTransfer.effectAllowed = "move";
                  e.dataTransfer.setData(SLOT_DND_MIME, slot.id);
                  e.dataTransfer.setData("text/plain", slot.id);
                }}
                onDragOver={(e) => {
                  if (isLocked) return;
                  if (
                    draggingSlotId &&
                    draggingSlotId !== slot.id &&
                    !Array.from(e.dataTransfer.types).includes("Files")
                  ) {
                    e.preventDefault();
                    e.stopPropagation();
                    e.dataTransfer.dropEffect = "move";
                    if (dropTargetSlotId !== slot.id) {
                      setDropTargetSlotId(slot.id);
                    }
                  }
                }}
                onDragLeave={(e) => {
                  if (
                    dropTargetSlotId === slot.id &&
                    !e.currentTarget.contains(e.relatedTarget as Node | null)
                  ) {
                    setDropTargetSlotId(null);
                  }
                }}
                onDrop={(e) => {
                  if (isLocked) return;
                  const sourceId =
                    draggingSlotId || e.dataTransfer.getData(SLOT_DND_MIME);
                  if (sourceId && !e.dataTransfer.files.length) {
                    e.preventDefault();
                    e.stopPropagation();
                    moveSlot(sourceId, idx);
                    setDraggingSlotId(null);
                    setDropTargetSlotId(null);
                  }
                }}
                onDragEnd={() => {
                  setDraggingSlotId(null);
                  setDropTargetSlotId(null);
                }}
                className={`rounded-xl border bg-white p-2.5 space-y-2 transition focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-[#0284C7] ${
                  isDraggingThis
                    ? "opacity-45 scale-[0.98] border-dashed border-[#0284C7]"
                    : isDropTarget
                    ? "border-[#0284C7] ring-2 ring-[#0284C7] bg-sky-50/50"
                    : slot.error
                    ? "border-rose-300 bg-rose-50/20"
                    : isCoverSlot
                    ? "border-emerald-400 ring-1 ring-emerald-400/40"
                    : isTikTokCoverSlot
                    ? "border-rose-500 ring-2 ring-rose-500/25 bg-rose-50/20"
                    : "border-slate-200"
                }`}
              >
                {/* Thumbnail Preview Box */}
                <div className="relative h-28 rounded-lg overflow-hidden bg-slate-100 select-none">
                  {slot.previewUrl ? (
                    <img
                      src={slot.previewUrl}
                      alt={slot.uploadingFileName || `Ảnh #${idx + 1}`}
                      className="h-full w-full object-cover opacity-75 pointer-events-none"
                    />
                  ) : slot.item?.media_kind === "video" ? (
                    <div className="h-full w-full flex flex-col items-center justify-center bg-slate-900 text-white text-[11px] p-2">
                      <Film className="w-6 h-6 text-sky-400 mb-1" />
                      <span className="truncate w-full text-center">
                        {slot.item.filename}
                      </span>
                    </div>
                  ) : slot.item ? (
                    <div className="h-full w-full pointer-events-none">
                      <AuthenticatedImage
                        bucket={slot.item.bucket}
                        filename={slot.item.filename}
                        spec="240x200x1"
                        className="h-full w-full object-cover"
                      />
                    </div>
                  ) : (
                    <div className="h-full w-full flex items-center justify-center text-[11px] text-slate-400 px-2 text-center">
                      {slot.error ? "Tải tệp thất bại" : "Đang chuẩn bị tệp..."}
                    </div>
                  )}

                  {/* Order & Cover Badge */}
                  <span
                    className={`absolute top-1.5 left-1.5 inline-flex items-center gap-1 rounded-md px-2 py-0.5 text-[10px] font-extrabold text-white shadow-xs ${
                      isCoverSlot
                        ? "bg-emerald-700"
                        : isTikTokCoverSlot
                        ? "bg-gradient-to-r from-[#FE2C55] to-rose-600"
                        : "bg-slate-900/85"
                    }`}
                  >
                    <GripVertical className="w-3 h-3 opacity-80" />
                    {isCoverSlot
                      ? "#1 · Ảnh bìa OA"
                      : isTikTokCoverSlot
                      ? `#${idx + 1} · Ảnh bìa TikTok`
                      : isZaloOa
                      ? `#${idx + 1} · Ảnh thân bài`
                      : `#${idx + 1}`}
                  </span>

                  {isDraggingThis && (
                    <span className="absolute top-1.5 right-1.5 rounded bg-[#0284C7] px-2 py-0.5 text-[10px] font-bold text-white">
                      Đang di chuyển
                    </span>
                  )}

                  {isDropTarget && (
                    <div className="absolute inset-0 bg-sky-600/20 flex items-center justify-center pointer-events-none">
                      <span className="rounded-lg bg-[#0284C7] px-2.5 py-1 text-[11px] font-extrabold text-white shadow">
                        Thả vào vị trí #{idx + 1}
                      </span>
                    </div>
                  )}

                  {slot.uploadingFileName && (
                    <div className="absolute inset-x-0 bottom-0 bg-slate-900/85 text-white px-2 py-1.5 text-[11px] flex items-center gap-1.5">
                      <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0 text-sky-300" />
                      <span className="truncate">
                        Đang tải {slot.uploadingFileName}...
                      </span>
                    </div>
                  )}
                </div>

                {/* Per-file Error Alert */}
                {slot.error && (
                  <p
                    role="alert"
                    className="text-[11px] font-semibold text-rose-700 break-words leading-snug"
                  >
                    {slot.error}
                    {slot.item ? " (Đã giữ nguyên ảnh trước đó)" : ""}
                  </p>
                )}

                {/* TikTok Cover Selection Pill */}
                {isTikTok && slot.item?.media_kind !== "video" && onPhotoCoverIndexChange && (
                  <button
                    type="button"
                    disabled={isLocked}
                    onClick={() => onPhotoCoverIndexChange(idx)}
                    className={`w-full inline-flex items-center justify-center gap-1.5 rounded-lg border px-2 py-1 text-[11px] font-bold transition ${
                      isTikTokCoverSlot
                        ? "border-rose-500 bg-rose-50 text-rose-700"
                        : "border-slate-200 bg-slate-50 text-slate-600 hover:border-rose-300 hover:text-rose-700"
                    }`}
                  >
                    <Star className={`w-3 h-3 ${isTikTokCoverSlot ? "fill-rose-600 text-rose-600" : ""}`} />
                    {isTikTokCoverSlot ? "Đang chọn làm Ảnh bìa TikTok" : `Chọn Ảnh #${idx + 1} làm Ảnh bìa`}
                  </button>
                )}

                {/* Per-image Caption Input (stays bound 1:1 to this slot across move/delete/replace) */}
                {!hidePerSlotCaption && slot.item?.media_kind !== "video" && (
                  <div>
                    <input
                      type="text"
                      maxLength={300}
                      disabled={isLocked}
                      value={slot.caption}
                      aria-label={`Chú thích cho ảnh vị trí số ${idx + 1}`}
                      onChange={(e) => updateSlotCaption(slot.id, e.target.value)}
                      placeholder={
                        isCoverSlot
                          ? "Chú thích ảnh #1 (lưu theo ảnh khi đổi vị trí)..."
                          : `Chú thích ảnh #${idx + 1} (tùy chọn)...`
                      }
                      className="w-full rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs text-slate-800 focus:border-[#0284C7] focus:bg-white focus:outline-none disabled:opacity-60"
                    />
                  </div>
                )}

                {/* Touch / Mouse Reorder, In-Place Replace, and Delete Controls */}
                <div className="grid grid-cols-4 gap-1">
                  <button
                    type="button"
                    disabled={isLocked || idx === 0}
                    aria-label={`Đưa ảnh ${idx + 1} lên trước`}
                    title="Đưa lên trước (←)"
                    onClick={() => moveSlot(slot.id, idx - 1)}
                    className="inline-flex items-center justify-center min-h-8 rounded-lg border border-slate-200 bg-slate-50 text-slate-700 hover:bg-sky-50 hover:text-[#0284C7] disabled:opacity-35"
                  >
                    <ArrowLeft className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    disabled={isLocked || idx === slots.length - 1}
                    aria-label={`Đưa ảnh ${idx + 1} ra sau`}
                    title="Đưa ra sau (→)"
                    onClick={() => moveSlot(slot.id, idx + 1)}
                    className="inline-flex items-center justify-center min-h-8 rounded-lg border border-slate-200 bg-slate-50 text-slate-700 hover:bg-sky-50 hover:text-[#0284C7] disabled:opacity-35"
                  >
                    <ArrowRight className="w-3.5 h-3.5" />
                  </button>
                  <button
                    type="button"
                    disabled={isLocked || Boolean(slot.uploadingFileName)}
                    aria-label={`Thay ảnh vị trí ${idx + 1}`}
                    title="Thay ảnh khác vào đúng vị trí này"
                    onClick={() => openFilePicker(slot.id)}
                    className="inline-flex items-center justify-center gap-1 min-h-8 rounded-lg border border-slate-200 bg-slate-50 px-1.5 text-[11px] font-bold text-slate-700 hover:bg-sky-50 hover:text-[#0284C7] disabled:opacity-35"
                  >
                    <Replace className="w-3.5 h-3.5" />
                    <span className="hidden xl:inline">Thay</span>
                  </button>
                  <button
                    type="button"
                    disabled={isLocked}
                    aria-label={`Xóa ảnh vị trí ${idx + 1}`}
                    title="Xóa ảnh này"
                    onClick={() => removeSlot(slot.id)}
                    className="inline-flex items-center justify-center gap-1 min-h-8 rounded-lg border border-rose-200 bg-rose-50 px-1.5 text-[11px] font-bold text-rose-700 hover:bg-rose-100 disabled:opacity-35"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                    <span className="hidden xl:inline">Xóa</span>
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </section>
  );
}

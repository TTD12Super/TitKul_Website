import React, { useEffect, useMemo, useState } from "react";
import { apiFetch } from "../lib/api";
import type { EditableSocialMediaItem } from "./SocialMediaEditor";
import type { EditableVideoItem, SocialAttachmentMode } from "./SocialVideoSection";
import type { SocialAccount } from "../lib/types";
import { AuthenticatedImage, Badge } from "./UiKit";
import {
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Download,
  EyeOff,
  Film,
  Globe,
  Image as ImageIcon,
  Loader2,
  Lock,
  MessageCircle,
  MoreHorizontal,
  Play,
  Share2,
  Sparkles,
  ThumbsUp,
  X,
} from "lucide-react";

export interface SocialLinkPreviewData {
  available: boolean;
  url: string;
  domain: string;
  site_name?: string | null;
  title?: string | null;
  description?: string | null;
  image_url?: string | null;
  local_bucket?: string | null;
  local_filename?: string | null;
  reason?: string;
}

const URL_IN_TEXT_RE = /https?:\/\/[^\s<>"')]+/i;

export function extractFirstUrlFromMessage(text: string): string {
  const m = text.match(URL_IN_TEXT_RE);
  if (!m) return "";
  return m[0].replace(/[.,;:!?)\]}»”’']+$/g, "");
}

function extractDomainLabel(rawUrl: string): string {
  try {
    return new URL(rawUrl).hostname.replace(/^www\./i, "").toUpperCase();
  } catch {
    return rawUrl.replace(/^https?:\/\//i, "").split("/")[0]?.toUpperCase() || "WEBSITE";
  }
}

function useSocialLinkPreview(targetUrl: string, enabled: boolean) {
  const [linkPreview, setLinkPreview] = useState<SocialLinkPreviewData | null>(null);
  const [loadingLinkPreview, setLoadingLinkPreview] = useState(false);

  useEffect(() => {
    if (!enabled || !targetUrl) {
      setLinkPreview(null);
      setLoadingLinkPreview(false);
      return;
    }
    let cancelled = false;
    setLoadingLinkPreview(true);
    const timer = window.setTimeout(() => {
      apiFetch<SocialLinkPreviewData>(
        `/api/admin/social/link-preview?url=${encodeURIComponent(targetUrl)}`
      )
        .then((res) => {
          if (!cancelled) setLinkPreview(res);
        })
        .catch(() => {
          if (!cancelled) setLinkPreview(null);
        })
        .finally(() => {
          if (!cancelled) setLoadingLinkPreview(false);
        });
    }, 300);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [targetUrl, enabled]);

  return { linkPreview, loadingLinkPreview };
}

function renderProxiedLinkImage(
  linkPreview: SocialLinkPreviewData | null,
  className: string,
  spec = "800x420x1"
) {
  if (!linkPreview) return null;
  if (linkPreview.local_bucket && linkPreview.local_filename) {
    return (
      <AuthenticatedImage
        bucket={linkPreview.local_bucket}
        filename={linkPreview.local_filename}
        spec={spec}
        alt={linkPreview.title || linkPreview.url}
        className={className}
      />
    );
  }
  if (linkPreview.image_url) {
    return (
      <AuthenticatedImage
        src={`/api/admin/social/link-preview/image?url=${encodeURIComponent(
          linkPreview.image_url
        )}`}
        alt={linkPreview.title || linkPreview.url}
        className={className}
      />
    );
  }
  return null;
}

function hasPreviewImage(lp: SocialLinkPreviewData | null): boolean {
  return Boolean(lp && ((lp.local_bucket && lp.local_filename) || lp.image_url));
}

function formatDurationMmSs(sec?: number | null): string {
  if (!sec || !Number.isFinite(sec) || sec <= 0) return "";
  const total = Math.round(sec);
  const mm = Math.floor(total / 60);
  const ss = total % 60;
  return `${mm}:${String(ss).padStart(2, "0")}`;
}

/** Render plain text with highlighted #hashtags and URLs like Facebook / Zalo */
function RichSocialText({
  text,
  accentClass = "text-[#0866FF]",
}: {
  text: string;
  accentClass?: string;
}) {
  const tokens = useMemo(() => {
    const pattern = /(https?:\/\/[^\s]+|#[\p{L}\p{N}_]+)/gu;
    const parts: Array<{ kind: "text" | "accent"; value: string }> = [];
    let last = 0;
    for (const m of text.matchAll(pattern)) {
      const idx = m.index ?? 0;
      if (idx > last) {
        parts.push({ kind: "text", value: text.slice(last, idx) });
      }
      parts.push({ kind: "accent", value: m[0] });
      last = idx + m[0].length;
    }
    if (last < text.length) {
      parts.push({ kind: "text", value: text.slice(last) });
    }
    return parts;
  }, [text]);

  return (
    <>
      {tokens.map((t, i) =>
        t.kind === "accent" ? (
          <span key={i} className={`${accentClass} font-medium break-all`}>
            {t.value}
          </span>
        ) : (
          <React.Fragment key={i}>{t.value}</React.Fragment>
        )
      )}
    </>
  );
}

/* ============================================================================
 * 1. ZALO OFFICIAL ACCOUNT (OA) AUTHENTIC PREVIEW CARD
 *    - Mode A: Trang đọc bài viết chi tiết (16:9 Cover -> Tiêu đề -> OA Info ->
 *              Sapô/Trích dẫn -> Đoạn văn thân bài -> Ảnh thân bài #2..#10 + caption)
 *    - Mode B: Thẻ bài trên Bảng tin OA / Tin nhắn Broadcast
 * ========================================================================== */

export function ZaloOaPreviewCard({
  attachmentMode,
  title,
  description,
  bodyText,
  status,
  comment,
  images,
  video,
  videoPreviewSrc,
  selectedAccount,
  importingLinkCover = false,
  onImportLinkPreview,
}: {
  attachmentMode: SocialAttachmentMode;
  title: string;
  description: string;
  bodyText: string;
  status: "show" | "hide";
  comment: "show" | "hide";
  images: EditableSocialMediaItem[];
  video: EditableVideoItem | null;
  videoPreviewSrc: string | null;
  selectedAccount?: SocialAccount;
  importingLinkCover?: boolean;
  onImportLinkPreview?: (
    preview: SocialLinkPreviewData,
    opts: { fillTitleAndSummary: boolean }
  ) => void;
}) {
  const [previewTab, setPreviewTab] = useState<"article" | "feed_card">("article");
  const [showSafeZone, setShowSafeZone] = useState(false);

  const oaName = selectedAccount?.display_name || "Công ty Cổ phần TITKUL";
  const cleanBody = bodyText.trim();
  const isVideoMode = attachmentMode === "video";
  const detectedBodyLink = useMemo(
    () => (!isVideoMode ? extractFirstUrlFromMessage(cleanBody) : ""),
    [cleanBody, isVideoMode]
  );
  const { linkPreview: zaloLinkPreview, loadingLinkPreview: loadingZaloLink } =
    useSocialLinkPreview(detectedBodyLink, !isVideoMode && Boolean(detectedBodyLink));
  const linkHasImage = hasPreviewImage(zaloLinkPreview);

  const firstNonUrlLine = useMemo(() => {
    for (const ln of cleanBody.split("\n")) {
      const t = ln.trim();
      if (t && !/^https?:\/\/\S+$/i.test(t)) return t.slice(0, 150);
    }
    return "";
  }, [cleanBody]);

  const resolvedTitle =
    title.trim() ||
    zaloLinkPreview?.title?.slice(0, 150) ||
    firstNonUrlLine ||
    "Tiêu đề bài viết Zalo OA (tối đa 150 ký tự)";
  const hasTitle = Boolean(title.trim() || zaloLinkPreview?.title);
  const cleanSummary = description.trim();

  const coverImage = isVideoMode ? video?.cover || images[0] || null : images[0] || null;
  const bodyImages = isVideoMode ? [] : images.slice(1, 10);

  const bodyParagraphs = useMemo(() => {
    if (!cleanBody) return [];
    return cleanBody
      .replace(/\r\n/g, "\n")
      .split(/\n\s*\n+/)
      .map((p) => p.trim())
      .filter(Boolean);
  }, [cleanBody]);

  return (
    <div
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3.5"
      data-testid="zalo-oa-preview"
    >
      {/* Card Header & View Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-extrabold text-slate-900">
            Xem trước bài viết Zalo OA
          </h3>
          <p className="text-[11px] text-slate-500">
            Đúng chuẩn Zalo OA Article (Bìa 16:9 • Tiêu đề • Sapô • Thân bài)
          </p>
        </div>
        <Badge tone={status === "show" ? "green" : "amber"}>
          {status === "show" ? "🌐 Công khai" : "👁️‍🗨️ Đăng ẩn"}
        </Badge>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="inline-flex rounded-xl bg-slate-100 p-1 text-[11px] font-bold">
          <button
            type="button"
            onClick={() => setPreviewTab("article")}
            className={`rounded-lg px-2.5 py-1 transition ${
              previewTab === "article"
                ? "bg-white text-[#0068FF] shadow-2xs"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Trang đọc chi tiết
          </button>
          <button
            type="button"
            onClick={() => setPreviewTab("feed_card")}
            className={`rounded-lg px-2.5 py-1 transition ${
              previewTab === "feed_card"
                ? "bg-white text-[#0068FF] shadow-2xs"
                : "text-slate-600 hover:text-slate-900"
            }`}
          >
            Thẻ Bảng tin / Broadcast
          </button>
        </div>

        {(coverImage || linkHasImage) && (
          <button
            type="button"
            onClick={() => setShowSafeZone((s) => !s)}
            className={`rounded-lg border px-2 py-1 text-[11px] font-semibold transition ${
              showSafeZone
                ? "border-[#0068FF] bg-blue-50 text-[#0068FF]"
                : "border-slate-200 text-slate-600 hover:bg-slate-50"
            }`}
            title="Zalo khuyến nghị đặt chữ & logo quan trọng trong vùng an toàn 14:9 ở giữa ảnh bìa 16:9"
          >
            {showSafeZone ? "Ẩn vùng 14:9" : "Khung an toàn 14:9"}
          </button>
        )}
      </div>

      {/* 1-Click Import Link Thumbnail & Metadata Bar for Zalo OA */}
      {!isVideoMode && detectedBodyLink && zaloLinkPreview?.available && onImportLinkPreview && (
        <div className="rounded-xl border border-sky-200 bg-sky-50/75 p-2.5 flex flex-wrap items-center justify-between gap-2 text-xs">
          <span className="text-slate-700 font-medium">
            🔗 Đã đọc được bài báo từ <strong>{zaloLinkPreview.domain}</strong>
          </span>
          <div className="flex flex-wrap items-center gap-1.5">
            {linkHasImage && !coverImage && (
              <button
                type="button"
                disabled={importingLinkCover}
                onClick={() =>
                  onImportLinkPreview(zaloLinkPreview, { fillTitleAndSummary: false })
                }
                className="inline-flex items-center gap-1 rounded-lg border border-sky-300 bg-white px-2.5 py-1 text-[11px] font-bold text-[#0068FF] hover:bg-sky-100 disabled:opacity-50"
              >
                {importingLinkCover ? (
                  <Loader2 className="w-3 h-3 animate-spin" />
                ) : (
                  <Download className="w-3 h-3" />
                )}
                Lấy Ảnh bìa từ Link
              </button>
            )}
            <button
              type="button"
              disabled={importingLinkCover}
              onClick={() =>
                onImportLinkPreview(zaloLinkPreview, { fillTitleAndSummary: true })
              }
              className="inline-flex items-center gap-1 rounded-lg bg-[#0068FF] px-2.5 py-1 text-[11px] font-bold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {importingLinkCover ? (
                <Loader2 className="w-3 h-3 animate-spin" />
              ) : (
                <Sparkles className="w-3 h-3" />
              )}
              {coverImage ? "Điền Tiêu đề & Tóm tắt từ Link" : "Lấy Ảnh bìa + Tiêu đề + Tóm tắt"}
            </button>
          </div>
        </div>
      )}

      {/* Mobile Phone Frame */}
      <div className="mx-auto w-full max-w-[380px] rounded-[1.75rem] border-[5px] border-slate-800 bg-white shadow-lg overflow-hidden">
        {/* Zalo App Top Bar */}
        <div className="bg-[#0068FF] px-3.5 py-2.5 text-white flex items-center justify-between">
          <div className="flex items-center gap-2 min-w-0">
            <ChevronLeft className="w-4 h-4 shrink-0" />
            <span className="text-xs font-bold truncate">{oaName}</span>
            <span
              title="Zalo OA xác thực"
              className="inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full bg-amber-400 text-[9px] font-black text-slate-950"
            >
              ✓
            </span>
          </div>
          <MoreHorizontal className="w-4 h-4 shrink-0 opacity-90" />
        </div>

        {status === "hide" && (
          <div className="bg-amber-50 border-b border-amber-200 px-3.5 py-1.5 flex items-center gap-1.5 text-[11px] font-semibold text-amber-800">
            <EyeOff className="w-3.5 h-3.5 shrink-0" />
            Chế độ Đăng ẩn: Người quan tâm OA chưa nhìn thấy bài này.
          </div>
        )}

        {previewTab === "article" ? (
          /* ---------------- MODE A: FULL ZALO OA ARTICLE READER ---------------- */
          <div className="max-h-[540px] overflow-y-auto bg-white">
            {/* 1. Top 16:9 Cover / Video Stage */}
            <div className="relative w-full aspect-video bg-slate-900 overflow-hidden">
              {isVideoMode ? (
                video && videoPreviewSrc ? (
                  <video
                    key={videoPreviewSrc}
                    src={videoPreviewSrc}
                    controls
                    playsInline
                    preload="metadata"
                    className="w-full h-full object-contain bg-black"
                  />
                ) : coverImage ? (
                  <>
                    <AuthenticatedImage
                      bucket={coverImage.bucket}
                      filename={coverImage.filename}
                      spec="640x360x1"
                      className="w-full h-full object-cover opacity-85"
                    />
                    <div className="absolute inset-0 flex items-center justify-center">
                      <div className="h-12 w-12 rounded-full bg-black/60 text-white flex items-center justify-center shadow-lg">
                        <Play className="w-5 h-5 fill-white ml-0.5" />
                      </div>
                    </div>
                  </>
                ) : (
                  <div className="w-full h-full flex flex-col items-center justify-center text-slate-300 px-4 text-center space-y-1">
                    <Film className="w-7 h-7 text-sky-400" />
                    <p className="text-xs font-bold">Chưa tải Video Zalo OA</p>
                    <p className="text-[10px] text-slate-400">
                      Bài video Zalo OA cần 1 tệp MP4 + 1 ảnh đại diện 16:9
                    </p>
                  </div>
                )
              ) : coverImage ? (
                <>
                  <AuthenticatedImage
                    bucket={coverImage.bucket}
                    filename={coverImage.filename}
                    spec="640x360x1"
                    className="w-full h-full object-cover"
                  />
                  <span className="absolute bottom-2 right-2 rounded bg-black/60 px-1.5 py-0.5 text-[10px] font-bold text-white">
                    Ảnh bìa 16:9
                  </span>
                </>
              ) : loadingZaloLink ? (
                <div className="w-full h-full bg-slate-200 animate-pulse flex items-center justify-center text-xs font-semibold text-slate-500">
                  Đang tải ảnh đại diện từ Link bài báo...
                </div>
              ) : linkHasImage ? (
                <>
                  {renderProxiedLinkImage(zaloLinkPreview, "w-full h-full object-cover", "640x360x1")}
                  <span className="absolute bottom-2 right-2 rounded bg-[#0068FF]/90 px-2 py-0.5 text-[10px] font-bold text-white shadow">
                    Ảnh bìa 16:9 (từ Link)
                  </span>
                </>
              ) : (
                <div className="w-full h-full flex flex-col items-center justify-center bg-slate-100 text-slate-500 px-4 text-center space-y-1">
                  <ImageIcon className="w-7 h-7 text-amber-500" />
                  <p className="text-xs font-bold text-slate-700">
                    Chưa có Ảnh bìa 16:9 (Ảnh #1)
                  </p>
                  <p className="text-[10px] text-slate-500">
                    Tải 1 ảnh làm bìa hoặc dán link bài báo để tự lấy ảnh đại diện 16:9.
                  </p>
                </div>
              )}

              {/* Optional 14:9 Safe Area Guide (87.5% centered width inside 16:9) */}
              {showSafeZone && (coverImage || linkHasImage) && (
                <div className="absolute inset-y-0 left-[6.25%] right-[6.25%] border-2 border-dashed border-amber-300 bg-amber-400/10 pointer-events-none flex items-start justify-center pt-1.5">
                  <span className="rounded bg-amber-400 px-1.5 py-0.5 text-[9px] font-extrabold text-slate-950 shadow">
                    Vùng an toàn 14:9
                  </span>
                </div>
              )}
            </div>

            {/* 2. Title + OA Author + Sapo + Body Paragraphs + Body Images */}
            <div className="p-4 space-y-3.5">
              {/* Article Title */}
              <h4
                className={`text-[17px] font-extrabold leading-snug break-words ${
                  hasTitle ? "text-slate-900" : "text-slate-400 italic"
                }`}
              >
                {resolvedTitle}
              </h4>

              {/* OA Identity Row */}
              <div className="flex items-center justify-between gap-2 pb-2.5 border-b border-slate-100">
                <div className="flex items-center gap-2 min-w-0">
                  <div className="h-7 w-7 rounded-full bg-[#0068FF] text-white flex items-center justify-center text-xs font-black shrink-0">
                    {oaName.charAt(0).toUpperCase()}
                  </div>
                  <div className="min-w-0">
                    <p className="text-xs font-bold text-slate-800 truncate flex items-center gap-1">
                      {oaName}
                      <CheckCircle2 className="w-3.5 h-3.5 text-amber-500 shrink-0" />
                    </p>
                    <p className="text-[10px] text-slate-400">Hôm nay • Zalo Official Account</p>
                  </div>
                </div>
                <span className="rounded-full bg-blue-50 px-2.5 py-1 text-[10px] font-extrabold text-[#0068FF] shrink-0">
                  Quan tâm
                </span>
              </div>

              {/* Sapo / Description Lead */}
              {cleanSummary ? (
                <div className="rounded-xl bg-slate-50 border-l-[3px] border-[#0068FF] px-3 py-2 text-xs font-semibold text-slate-700 leading-relaxed break-words">
                  {cleanSummary}
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-amber-300 bg-amber-50/70 px-3 py-2 text-[11px] text-amber-800">
                  Chưa có <strong>Tóm tắt ngắn / Sapô</strong> (bắt buộc 1–300 ký tự trước khi xuất bản lên Zalo OA).
                </div>
              )}

              {/* Body Content */}
              {isVideoMode ? (
                <p className="text-[11px] text-slate-500 italic">
                  Lưu ý: Với định dạng Bài Video Zalo OA (`type: video`), Zalo hiển thị Video kèm Tiêu đề, Ảnh đại diện 16:9 và đoạn Tóm tắt phía trên.
                </p>
              ) : (
                <div className="space-y-3 text-[13px] leading-relaxed text-slate-800">
                  {bodyParagraphs.length > 0 ? (
                    bodyParagraphs.map((para, idx) => (
                      <p key={idx} className="whitespace-pre-line break-words">
                        <RichSocialText text={para} accentClass="text-[#0068FF]" />
                      </p>
                    ))
                  ) : (
                    <p className="text-xs italic text-slate-400">
                      Nội dung chi tiết các đoạn văn thân bài sẽ hiển thị tại đây...
                    </p>
                  )}

                  {/* Embedded Zalo Rich Link Preview Card when body contains a URL */}
                  {detectedBodyLink && (loadingZaloLink || zaloLinkPreview?.available) && (
                    <a
                      href={detectedBodyLink}
                      target="_blank"
                      rel="noreferrer"
                      className="block rounded-xl border border-slate-200 bg-slate-50/90 overflow-hidden hover:bg-slate-100 transition"
                    >
                      {loadingZaloLink ? (
                        <div className="w-full aspect-[1.91/1] bg-slate-200 animate-pulse flex items-center justify-center text-[11px] font-semibold text-slate-500">
                          Đang tải thẻ bài báo...
                        </div>
                      ) : (
                        linkHasImage && (
                          <div className="w-full aspect-[1.91/1] bg-slate-200 overflow-hidden">
                            {renderProxiedLinkImage(
                              zaloLinkPreview,
                              "w-full h-full object-cover",
                              "640x360x1"
                            )}
                          </div>
                        )
                      )}
                      <div className="p-2.5 space-y-0.5">
                        <p className="text-[10px] font-bold uppercase tracking-wide text-[#0068FF]">
                          {zaloLinkPreview?.domain || extractDomainLabel(detectedBodyLink)}
                        </p>
                        <p className="text-xs font-extrabold text-slate-900 line-clamp-2 leading-snug">
                          {zaloLinkPreview?.title || detectedBodyLink}
                        </p>
                        {zaloLinkPreview?.description && (
                          <p className="text-[11px] text-slate-500 line-clamp-2 leading-snug">
                            {zaloLinkPreview.description}
                          </p>
                        )}
                      </div>
                    </a>
                  )}

                  {/* Body Images #2..#10 in exact saved order with captions */}
                  {bodyImages.map((img, idx) => (
                    <figure key={`${img.bucket}-${img.filename}-${idx}`} className="space-y-1 pt-1">
                      <div className="overflow-hidden rounded-xl border border-slate-200 bg-slate-50">
                        <AuthenticatedImage
                          bucket={img.bucket}
                          filename={img.filename}
                          spec="640x480x3"
                          className="w-full h-auto object-contain"
                        />
                      </div>
                      <figcaption className="text-center text-[11px] italic text-slate-500 px-2">
                        {img.caption?.trim() || `Ảnh minh họa #${idx + 2}`}
                      </figcaption>
                    </figure>
                  ))}
                </div>
              )}

              {/* Bottom Zalo Interaction & Comment Status */}
              <div className="pt-3 mt-2 border-t border-slate-100 space-y-2">
                <div className="flex items-center justify-between text-[11px] font-semibold text-slate-500">
                  <span className="inline-flex items-center gap-1">
                    <ThumbsUp className="w-3.5 h-3.5 text-[#0068FF]" /> Thích
                  </span>
                  <span className="inline-flex items-center gap-1">
                    <Share2 className="w-3.5 h-3.5" /> Chia sẻ qua Zalo
                  </span>
                </div>
                {comment === "show" ? (
                  <div className="rounded-full bg-slate-100 px-3.5 py-2 text-[11px] text-slate-400">
                    Nhập bình luận của bạn...
                  </div>
                ) : (
                  <div className="rounded-xl bg-slate-50 px-3 py-1.5 text-center text-[11px] text-slate-400">
                    Bài viết đã tắt tính năng bình luận
                  </div>
                )}
              </div>
            </div>
          </div>
        ) : (
          /* ---------------- MODE B: ZALO OA FEED / BROADCAST CARD ---------------- */
          <div className="bg-[#E4E8F0] p-3.5 space-y-2.5">
            <p className="text-center text-[10px] font-semibold text-slate-500">
              Hôm nay • Tin bài trên tường OA / Tin nhắn Broadcast
            </p>
            <div className="rounded-2xl bg-white shadow-xs overflow-hidden border border-slate-200/80">
              <div className="relative w-full aspect-video bg-slate-200 overflow-hidden">
                {coverImage ? (
                  <AuthenticatedImage
                    bucket={coverImage.bucket}
                    filename={coverImage.filename}
                    spec="640x360x1"
                    className="w-full h-full object-cover"
                  />
                ) : linkHasImage ? (
                  renderProxiedLinkImage(zaloLinkPreview, "w-full h-full object-cover", "640x360x1")
                ) : (
                  <div className="w-full h-full flex items-center justify-center text-xs font-semibold text-slate-400">
                    Chưa có Ảnh bìa 16:9
                  </div>
                )}
                {isVideoMode && (
                  <div className="absolute inset-0 flex items-center justify-center bg-black/20">
                    <div className="h-10 w-10 rounded-full bg-black/65 text-white flex items-center justify-center">
                      <Play className="w-4 h-4 fill-white ml-0.5" />
                    </div>
                    {video?.duration_sec ? (
                      <span className="absolute bottom-2 right-2 rounded bg-black/75 px-1.5 py-0.5 text-[10px] font-bold text-white">
                        {formatDurationMmSs(video.duration_sec)}
                      </span>
                    ) : null}
                  </div>
                )}
              </div>
              <div className="p-3.5 space-y-1.5">
                <h4 className="text-sm font-extrabold text-slate-900 line-clamp-2 leading-snug">
                  {resolvedTitle}
                </h4>
                <p className="text-xs text-slate-500 line-clamp-2 leading-relaxed">
                  {cleanSummary || "Đoạn tóm tắt Sapô (tối đa 300 ký tự) sẽ hiển thị ở đây để thu hút người đọc bấm xem..."}
                </p>
                <div className="pt-2 mt-1 border-t border-slate-100 flex items-center justify-between text-xs font-bold text-[#0068FF]">
                  <span>Xem chi tiết bài viết</span>
                  <ChevronRight className="w-4 h-4" />
                </div>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

/* ============================================================================
 * 2. FACEBOOK FANPAGE AUTHENTIC FEED PREVIEW CARD
 *    - Exact multi-photo grid layout (1, 2, 3, 4, 5+ photos with +N counter)
 *      adapting dynamically to Image #1's real orientation (landscape/portrait/square)
 *    - Interactive "... Xem thêm" truncation, Video player, Link card & Admin-only mode
 * ========================================================================== */

type LeadOrientation = "landscape" | "portrait" | "square";

export function FacebookPagePreviewCard({
  attachmentMode,
  message,
  link,
  published,
  images,
  video,
  videoPreviewSrc,
  selectedAccount,
}: {
  attachmentMode: SocialAttachmentMode;
  message: string;
  link: string;
  published: boolean;
  images: EditableSocialMediaItem[];
  video: EditableVideoItem | null;
  videoPreviewSrc: string | null;
  selectedAccount?: SocialAccount;
}) {
  const [expandedText, setExpandedText] = useState(false);
  const [leadOrientation, setLeadOrientation] = useState<LeadOrientation>("landscape");
  const [lightboxIdx, setLightboxIdx] = useState<number | null>(null);

  const pageName = selectedAccount?.display_name || "Công ty Cổ phần TITKUL";
  const cleanMessage = message.trim();
  const explicitLink = link.trim();
  const inferredMessageLink = useMemo(
    () => (!explicitLink ? extractFirstUrlFromMessage(cleanMessage) : ""),
    [explicitLink, cleanMessage]
  );
  const cleanLink = explicitLink || inferredMessageLink;
  const isVideoMode = attachmentMode === "video" && Boolean(video);
  const photoCount = !isVideoMode ? images.length : 0;

  const { linkPreview, loadingLinkPreview } = useSocialLinkPreview(
    cleanLink,
    !isVideoMode && photoCount === 0 && Boolean(cleanLink)
  );

  // Reset orientation default when lead image changes
  const leadImageKey = images[0] ? `${images[0].bucket}/${images[0].filename}` : "";
  useEffect(() => {
    setLeadOrientation("landscape");
  }, [leadImageKey]);

  const handleLeadImgLoad = (e: React.SyntheticEvent<HTMLImageElement>) => {
    const { naturalWidth, naturalHeight } = e.currentTarget;
    if (!naturalWidth || !naturalHeight) return;
    const ratio = naturalWidth / naturalHeight;
    if (ratio > 1.12) setLeadOrientation("landscape");
    else if (ratio < 0.88) setLeadOrientation("portrait");
    else setLeadOrientation("square");
  };

  // Facebook truncates after ~240 chars or > 4 lines
  const lines = cleanMessage ? cleanMessage.split("\n") : [];
  const shouldTruncate = cleanMessage.length > 240 || lines.length > 5;
  const displayedMessage = useMemo(() => {
    if (!shouldTruncate || expandedText) return cleanMessage;
    if (lines.length > 5) {
      return lines.slice(0, 4).join("\n").slice(0, 240).trimEnd();
    }
    return cleanMessage.slice(0, 240).trimEnd();
  }, [cleanMessage, shouldTruncate, expandedText, lines]);

  // Short status without media/link gets large Facebook typography
  const isLargeTextPost =
    !isVideoMode && photoCount === 0 && !cleanLink && cleanMessage.length > 0 && cleanMessage.length <= 130;

  const renderTile = (
    img: EditableSocialMediaItem,
    idx: number,
    className: string,
    extraOverlayCount = 0
  ) => (
    <button
      key={`${img.bucket}-${img.filename}-${idx}`}
      type="button"
      onClick={() => setLightboxIdx(idx)}
      title={`Bấm để xem ảnh #${idx + 1} (${img.filename})`}
      className={`relative overflow-hidden bg-slate-200 group focus:outline-none ${className}`}
    >
      <AuthenticatedImage
        bucket={img.bucket}
        filename={img.filename}
        spec="800x800x3"
        onLoad={idx === 0 ? handleLeadImgLoad : undefined}
        className="w-full h-full object-cover transition duration-200 group-hover:brightness-95"
      />
      {extraOverlayCount > 0 && (
        <div className="absolute inset-0 bg-black/55 flex items-center justify-center">
          <span className="text-2xl font-extrabold text-white tracking-tight">
            +{extraOverlayCount}
          </span>
        </div>
      )}
    </button>
  );

  const renderFacebookPhotoGrid = () => {
    if (photoCount === 0) return null;

    if (photoCount === 1) {
      const img = images[0];
      return (
        <button
          type="button"
          onClick={() => setLightboxIdx(0)}
          className="w-full bg-slate-100 overflow-hidden block focus:outline-none"
        >
          <AuthenticatedImage
            bucket={img.bucket}
            filename={img.filename}
            spec="800x800x3"
            onLoad={handleLeadImgLoad}
            className="w-full max-h-[420px] object-cover"
          />
        </button>
      );
    }

    if (photoCount === 2) {
      // Landscape -> 2 horizontal rows; Portrait/Square -> 2 side-by-side columns
      return leadOrientation === "landscape" ? (
        <div className="grid grid-rows-2 gap-0.5 h-[320px] bg-white">
          {renderTile(images[0], 0, "w-full h-full")}
          {renderTile(images[1], 1, "w-full h-full")}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-0.5 h-[300px] bg-white">
          {renderTile(images[0], 0, "w-full h-full")}
          {renderTile(images[1], 1, "w-full h-full")}
        </div>
      );
    }

    if (photoCount === 3) {
      // Lead landscape -> Top hero + 2 bottom columns; Lead portrait/square -> Left tall hero + 2 stacked right
      return leadOrientation === "landscape" ? (
        <div className="grid grid-rows-2 gap-0.5 h-[340px] bg-white">
          {renderTile(images[0], 0, "w-full h-full")}
          <div className="grid grid-cols-2 gap-0.5 h-full">
            {renderTile(images[1], 1, "w-full h-full")}
            {renderTile(images[2], 2, "w-full h-full")}
          </div>
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-0.5 h-[340px] bg-white">
          {renderTile(images[0], 0, "w-full h-full")}
          <div className="grid grid-rows-2 gap-0.5 h-full">
            {renderTile(images[1], 1, "w-full h-full")}
            {renderTile(images[2], 2, "w-full h-full")}
          </div>
        </div>
      );
    }

    if (photoCount === 4) {
      if (leadOrientation === "square") {
        return (
          <div className="grid grid-cols-2 grid-rows-2 gap-0.5 h-[340px] bg-white">
            {images.slice(0, 4).map((img, i) => renderTile(img, i, "w-full h-full"))}
          </div>
        );
      }
      if (leadOrientation === "landscape") {
        return (
          <div className="flex flex-col gap-0.5 h-[350px] bg-white">
            {renderTile(images[0], 0, "w-full h-[60%]")}
            <div className="grid grid-cols-3 gap-0.5 h-[40%]">
              {renderTile(images[1], 1, "w-full h-full")}
              {renderTile(images[2], 2, "w-full h-full")}
              {renderTile(images[3], 3, "w-full h-full")}
            </div>
          </div>
        );
      }
      // Portrait lead
      return (
        <div className="flex gap-0.5 h-[350px] bg-white">
          {renderTile(images[0], 0, "w-[60%] h-full")}
          <div className="grid grid-rows-3 gap-0.5 w-[40%] h-full">
            {renderTile(images[1], 1, "w-full h-full")}
            {renderTile(images[2], 2, "w-full h-full")}
            {renderTile(images[3], 3, "w-full h-full")}
          </div>
        </div>
      );
    }

    // 5..10 photos: Authentic Facebook 5-tile collage (Top: 2 equal tiles, Bottom: 3 equal tiles with +N on 5th tile)
    const overflowCount = photoCount > 5 ? photoCount - 4 : 0;
    return (
      <div className="flex flex-col gap-0.5 h-[350px] bg-white">
        <div className="grid grid-cols-2 gap-0.5 h-[55%]">
          {renderTile(images[0], 0, "w-full h-full")}
          {renderTile(images[1], 1, "w-full h-full")}
        </div>
        <div className="grid grid-cols-3 gap-0.5 h-[45%]">
          {renderTile(images[2], 2, "w-full h-full")}
          {renderTile(images[3], 3, "w-full h-full")}
          {renderTile(images[4], 4, "w-full h-full", overflowCount)}
        </div>
      </div>
    );
  };

  return (
    <div
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
      data-testid="facebook-page-preview"
    >
      {/* Wrapper Header */}
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h3 className="text-sm font-extrabold text-slate-900">
            Xem trước bài đăng Facebook Fanpage
          </h3>
          <p className="text-[11px] text-slate-500">
            {photoCount > 1
              ? `Bố cục lưới ${photoCount} ảnh tự động theo khung Ảnh #1 (${
                  leadOrientation === "landscape"
                    ? "Ngang"
                    : leadOrientation === "portrait"
                    ? "Dọc"
                    : "Vuông 1:1"
                })`
              : "Mô phỏng thẻ bài thực tế trên Bảng tin Facebook"}
          </p>
        </div>
        <Badge tone={published ? "green" : "amber"}>
          {published ? "🌐 Công khai" : "🔒 Chỉ Admin"}
        </Badge>
      </div>

      {/* Authentic Facebook Feed Surface */}
      <div className="rounded-2xl bg-[#F0F2F5] p-3">
        <div className="mx-auto w-full max-w-[420px] rounded-xl bg-white shadow-sm border border-slate-200/80 overflow-hidden">
          {!published && (
            <div className="bg-amber-50 border-b border-amber-200 px-3.5 py-1.5 flex items-center gap-1.5 text-[11px] font-semibold text-amber-800">
              <Lock className="w-3.5 h-3.5 shrink-0" />
              Bài đăng ẩn (Unpublished): Chỉ Quản trị viên Fanpage nhìn thấy.
            </div>
          )}

          {/* 1. FB Post Header */}
          <div className="px-3.5 pt-3 pb-2 flex items-start justify-between gap-2">
            <div className="flex items-center gap-2.5 min-w-0">
              <div className="h-10 w-10 rounded-full bg-[#0866FF] text-white flex items-center justify-center text-sm font-black shrink-0 shadow-2xs">
                {pageName.charAt(0).toUpperCase()}
              </div>
              <div className="min-w-0">
                <p className="text-[14px] font-bold text-[#050505] leading-tight truncate flex items-center gap-1">
                  {pageName}
                  <span
                    title="Fanpage"
                    className="inline-flex h-3.5 w-3.5 shrink-0 items-center justify-center rounded-full bg-[#0866FF] text-[9px] font-black text-white"
                  >
                    ✓
                  </span>
                </p>
                <div className="mt-0.5 flex items-center gap-1 text-[12px] text-[#65676B]">
                  <span>Vừa xong</span>
                  <span>·</span>
                  {published ? (
                    <Globe className="w-3 h-3" />
                  ) : (
                    <Lock className="w-3 h-3 text-amber-600" />
                  )}
                </div>
              </div>
            </div>

            <div className="flex items-center gap-1 text-[#65676B] shrink-0">
              <span className="p-1 rounded-full hover:bg-slate-100">
                <MoreHorizontal className="w-4 h-4" />
              </span>
              <span className="p-1 rounded-full hover:bg-slate-100">
                <X className="w-4 h-4" />
              </span>
            </div>
          </div>

          {/* 2. FB Status Text with authentic "... Xem thêm" */}
          <div className="px-3.5 pb-2.5">
            {cleanMessage ? (
              <div
                className={`text-[#050505] whitespace-pre-line break-words ${
                  isLargeTextPost ? "text-[18px] leading-snug font-normal py-1" : "text-[14px] leading-[1.42]"
                }`}
              >
                <RichSocialText text={displayedMessage} accentClass="text-[#0866FF]" />
                {shouldTruncate && !expandedText && (
                  <>
                    {"... "}
                    <button
                      type="button"
                      onClick={() => setExpandedText(true)}
                      className="font-semibold text-[#65676B] hover:underline"
                    >
                      Xem thêm
                    </button>
                  </>
                )}
                {shouldTruncate && expandedText && (
                  <button
                    type="button"
                    onClick={() => setExpandedText(false)}
                    className="ml-1.5 text-xs font-semibold text-[#65676B] hover:underline"
                  >
                    Thu gọn
                  </button>
                )}
              </div>
            ) : (
              <p className="text-[13px] italic text-slate-400">
                Nội dung status và #hashtag của Fanpage sẽ hiển thị tại đây...
              </p>
            )}
          </div>

          {/* 3. Media Stage: Video OR Multi-Photo Grid OR Link Preview Card */}
          {isVideoMode && video ? (
            <div className="relative w-full bg-black overflow-hidden">
              {videoPreviewSrc ? (
                <video
                  key={videoPreviewSrc}
                  src={videoPreviewSrc}
                  controls
                  playsInline
                  preload="metadata"
                  className="w-full max-h-[420px] mx-auto object-contain"
                />
              ) : video.cover ? (
                <div className="relative">
                  <AuthenticatedImage
                    bucket={video.cover.bucket}
                    filename={video.cover.filename}
                    spec="720x480x1"
                    className="w-full max-h-[380px] object-cover opacity-90"
                  />
                  <div className="absolute inset-0 flex items-center justify-center">
                    <div className="h-14 w-14 rounded-full bg-black/60 border-2 border-white text-white flex items-center justify-center">
                      <Play className="w-6 h-6 fill-white ml-0.5" />
                    </div>
                  </div>
                </div>
              ) : (
                <div className="py-14 flex flex-col items-center justify-center text-slate-300 space-y-1.5">
                  <Film className="w-8 h-8 text-[#0866FF]" />
                  <p className="text-xs font-bold">{video.original_name || video.filename}</p>
                  {video.duration_sec ? (
                    <span className="text-[11px] text-slate-400">
                      Thời lượng: {formatDurationMmSs(video.duration_sec)}
                    </span>
                  ) : null}
                </div>
              )}
            </div>
          ) : photoCount > 0 ? (
            renderFacebookPhotoGrid()
          ) : cleanLink ? (
            /* Authentic Facebook Open Graph Link Share Card (works for links in text OR link field!) */
            <a
              href={cleanLink}
              target="_blank"
              rel="noreferrer"
              className="block border-y border-slate-200 bg-[#F0F2F5] hover:bg-slate-200/70 transition overflow-hidden"
            >
              {loadingLinkPreview ? (
                <div className="w-full aspect-[1.91/1] bg-slate-200/80 animate-pulse flex items-center justify-center text-xs font-semibold text-slate-500">
                  Đang tải ảnh đại diện & tiêu đề bài báo...
                </div>
              ) : hasPreviewImage(linkPreview) ? (
                <div className="w-full aspect-[1.91/1] bg-slate-200 overflow-hidden">
                  {renderProxiedLinkImage(linkPreview, "w-full h-full object-cover", "800x420x1")}
                </div>
              ) : null}

              <div className="px-3.5 py-2.5 space-y-0.5">
                <p className="text-[11px] font-medium uppercase tracking-wide text-[#65676B]">
                  {linkPreview?.domain || extractDomainLabel(cleanLink)}
                </p>
                <p className="text-[15px] font-bold text-[#050505] line-clamp-2 leading-snug break-words">
                  {linkPreview?.title || cleanLink}
                </p>
                {linkPreview?.description ? (
                  <p className="text-[13px] text-[#65676B] line-clamp-1 leading-snug">
                    {linkPreview.description}
                  </p>
                ) : !loadingLinkPreview ? (
                  <p className="text-[12px] text-[#65676B] line-clamp-1 break-all">
                    {cleanLink}
                  </p>
                ) : null}
              </div>
            </a>
          ) : null}

          {/* Helpful note if link was auto-detected inside message body */}
          {!explicitLink && inferredMessageLink && photoCount === 0 && !isVideoMode && (
            <div className="bg-emerald-50/80 border-b border-emerald-100 px-3.5 py-1.5 text-[11px] font-medium text-emerald-800">
              ✓ Đã tự nhận diện liên kết bài viết trong nội dung và dựng thẻ xem trước như trên Facebook.
            </div>
          )}

          {/* Helpful note if user filled explicit Link AND also attached Photos/Video */}
          {explicitLink && (photoCount > 0 || isVideoMode) && (
            <div className="bg-sky-50 border-t border-sky-100 px-3.5 py-1.5 text-[11px] text-sky-800">
              💡 Khi đính kèm Ảnh/Video, Facebook ưu tiên hiển thị khung Ảnh/Video (không hiện thẻ Link rời). Hãy chèn link trực tiếp vào phần chữ phía trên nếu cần.
            </div>
          )}

          {/* 4. FB Engagement Counts & Action Bar */}
          <div className="px-3.5 pt-2.5 pb-1.5 space-y-2">
            <div className="flex items-center justify-between text-[12px] text-[#65676B]">
              <div className="flex items-center gap-1">
                <span className="inline-flex -space-x-1">
                  <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-[#0866FF] text-[9px] text-white ring-1 ring-white">
                    👍
                  </span>
                  <span className="inline-flex h-4 w-4 items-center justify-center rounded-full bg-rose-500 text-[9px] text-white ring-1 ring-white">
                    ❤️
                  </span>
                </span>
                <span className="ml-1">Hãy là người đầu tiên thích bài viết</span>
              </div>
              <span>0 bình luận</span>
            </div>

            <div className="border-t border-slate-200 pt-1 grid grid-cols-3 gap-1 text-[13px] font-semibold text-[#65676B]">
              <div className="flex items-center justify-center gap-1.5 rounded-lg py-1.5 hover:bg-slate-100 select-none">
                <ThumbsUp className="w-4 h-4" /> Thích
              </div>
              <div className="flex items-center justify-center gap-1.5 rounded-lg py-1.5 hover:bg-slate-100 select-none">
                <MessageCircle className="w-4 h-4" /> Bình luận
              </div>
              <div className="flex items-center justify-center gap-1.5 rounded-lg py-1.5 hover:bg-slate-100 select-none">
                <Share2 className="w-4 h-4" /> Chia sẻ
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Interactive Photo Lightbox when clicking any tile in the grid */}
      {lightboxIdx !== null && images[lightboxIdx] && (
        <div
          className="fixed inset-0 z-50 bg-black/80 flex items-center justify-center p-4"
          onClick={() => setLightboxIdx(null)}
        >
          <div
            className="relative max-w-2xl w-full rounded-2xl bg-slate-950 p-3 shadow-2xl space-y-2"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between text-xs text-white px-1">
              <span className="font-bold">
                Ảnh #{lightboxIdx + 1} / {images.length} — {images[lightboxIdx].filename}
              </span>
              <button
                type="button"
                onClick={() => setLightboxIdx(null)}
                className="rounded-lg bg-white/10 p-1 hover:bg-white/20"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="relative flex items-center justify-center max-h-[75vh] overflow-hidden rounded-xl bg-black">
              <AuthenticatedImage
                bucket={images[lightboxIdx].bucket}
                filename={images[lightboxIdx].filename}
                spec="1080x1080x3"
                className="max-h-[72vh] w-auto object-contain"
              />
              {images.length > 1 && (
                <>
                  <button
                    type="button"
                    onClick={() =>
                      setLightboxIdx((i) => ((i ?? 0) - 1 + images.length) % images.length)
                    }
                    className="absolute left-2 top-1/2 -translate-y-1/2 rounded-full bg-black/60 p-2 text-white hover:bg-black/80"
                  >
                    <ChevronLeft className="w-5 h-5" />
                  </button>
                  <button
                    type="button"
                    onClick={() => setLightboxIdx((i) => ((i ?? 0) + 1) % images.length)}
                    className="absolute right-2 top-1/2 -translate-y-1/2 rounded-full bg-black/60 p-2 text-white hover:bg-black/80"
                  >
                    <ChevronRight className="w-5 h-5" />
                  </button>
                </>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

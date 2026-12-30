import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  SocialMediaEditor,
  normalizeMediaItems,
  useSocialMedia,
} from "../components/SocialMediaEditor";
import {
  type EditableVideoItem,
  type SocialAttachmentMode,
  SocialVideoSection,
  buildCombinedMediaPayload,
  evaluateVideoChannelsPreflight,
  resolveTargetSplitMedia,
  useSocialVideo,
} from "../components/SocialVideoSection";
import {
  DEFAULT_TIKTOK_FORM_STATE,
  TikTokDedicatedForm,
  TikTokPhonePreviewCard,
  type TikTokCreatorInfoData,
  type TikTokFormState,
  buildTikTokBasePostFields,
  buildTikTokTargetPayload,
  deriveTikTokFormStateFromTarget,
  validateTikTokBeforePublish,
} from "../components/TikTokDedicatedComposer";
import {
  FacebookPagePreviewCard,
  ZaloOaPreviewCard,
  extractFirstUrlFromMessage,
  type SocialLinkPreviewData,
} from "../components/SocialPlatformPreviews";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { ApiError, apiFetch, fetchAuthenticatedBlob, thumbUrl } from "../lib/api";
import {
  cancelQueuedJobsForPost,
  computeSocialPostFingerprint,
  extractSummaryFromBody,
  invalidateSocialDraftCachesForPost,
  ZALO_OA_SUMMARY_REQUIRED_MSG,
  zaloOaHtmlToPlainText,
} from "../lib/socialSummary";
import type {
  SocialAccount,
  SocialCapability,
  SocialMediaRef,
  SocialPost,
  SocialTarget,
} from "../lib/types";
import { useApp } from "../context/AppContext";
import { AuthenticatedImage, Badge, Modal } from "../components/UiKit";
import { PlatformBrandLogo } from "../components/SocialBrandIcons";
import {
  Plus,
  Sparkles,
  ImagePlus,
  QrCode,
  Send,
  CalendarClock,
  RefreshCw,
  Trash2,
  ExternalLink,
  CheckCircle2,
  AlertTriangle,
  Copy,
  Loader2,
  Upload,
  Eye,
  RotateCcw,
  UserCheck,
  Ban,
  Save,
  Film,
  ChevronDown,
  ChevronUp,
  CopyPlus,
  Layers,
  KeyRound,
  ClipboardList,
} from "lucide-react";
import { SocialApiConfigView, SocialMultiPostView } from "./SocialMultiAndConfigViews";
import { SocialPublicationsManagerView } from "./SocialPublicationsManagerView";

type PlatformKey = "zalo_oa" | "zalo_personal" | "facebook_page" | "tiktok";
type SocialViewMode = "multi" | "publications" | PlatformKey | "config";

interface PlatformMeta {
  key: PlatformKey;
  shortLabel: string;
  fullTitle: string;
  subtitle: string;
  accentBg: string;
  accentText: string;
  accentBorder: string;
  defaultAspectRatio: string;
  allowVideo: boolean;
}

const PLATFORMS: Record<PlatformKey, PlatformMeta> = {
  zalo_oa: {
    key: "zalo_oa",
    shortLabel: "Zalo OA",
    fullTitle: "Đăng bài Zalo Official Account (OA)",
    subtitle:
      "Soạn bài viết chuẩn Zalo OA Article (Tiêu đề, Tóm tắt Sapô, Ảnh bìa + Ảnh thân bài) và xuất bản qua API chính thức.",
    accentBg: "bg-sky-50",
    accentText: "text-sky-700",
    accentBorder: "border-sky-200",
    defaultAspectRatio: "16:9",
    allowVideo: false,
  },
  zalo_personal: {
    key: "zalo_personal",
    shortLabel: "Zalo cá nhân",
    fullTitle: "Đăng bài Zalo Cá nhân (Quét QR Di động)",
    subtitle:
      "Không cần mật khẩu hay kết nối tài khoản. Nhập nội dung + tải ảnh → Bấm 1 nút tạo Mã QR để điện thoại quét và đăng lên Zalo trong 5 giây.",
    accentBg: "bg-blue-50",
    accentText: "text-[#1267CC]",
    accentBorder: "border-blue-200",
    defaultAspectRatio: "1:1",
    allowVideo: true,
  },
  facebook_page: {
    key: "facebook_page",
    shortLabel: "Facebook Fanpage",
    fullTitle: "Đăng bài Facebook Fanpage",
    subtitle:
      "Đăng bài viết văn bản, liên kết, ảnh đơn hoặc album nhiều ảnh (2–10 tấm) trực tiếp lên Fanpage qua Meta Graph API.",
    accentBg: "bg-indigo-50",
    accentText: "text-indigo-700",
    accentBorder: "border-indigo-200",
    defaultAspectRatio: "1:1",
    allowVideo: false,
  },
  tiktok: {
    key: "tiktok",
    shortLabel: "TikTok",
    fullTitle: "Đăng Video & Ảnh trượt TikTok",
    subtitle:
      "Gửi bản nháp sang hộp thư ứng dụng TikTok (để ghép nhạc xu hướng) hoặc đăng trực tiếp qua TikTok Content Posting API.",
    accentBg: "bg-purple-50",
    accentText: "text-purple-700",
    accentBorder: "border-purple-200",
    defaultAspectRatio: "9:16",
    allowVideo: true,
  },
};

const PLATFORM_ORDER: PlatformKey[] = [
  "zalo_oa",
  "zalo_personal",
  "facebook_page",
  "tiktok",
];

interface CapabilitiesEnvelope {
  encryption: { configured: boolean; active_key_version: number };
  oauth: { callback_base_https_public: boolean; redirect_allowlist_configured: boolean };
  media: { public_base_configured: boolean; https_public: boolean };
  ai: {
    text: { configured: boolean; provider: string; model: string };
    image: { configured: boolean; provider?: string; model?: string };
  };
  platforms: Record<string, SocialCapability>;
}

interface SharePackageCreated {
  package_id: number;
  target_id: number;
  post_id: number;
  share_url: string;
  qr_png_url: string;
  qr_download_url: string;
  expires_at: string;
  allow_mobile_confirm: boolean;
  media_count: number;
  caption_preview: string;
}

interface SharePackageHistoryItem {
  id: number;
  expires_at: string | null;
  revoked_at: string | null;
  is_active: boolean;
  open_count: number;
  last_opened_at: string | null;
  created_at: string | null;
}

function resolveViewMode(raw?: string): SocialViewMode {
  if (
    raw === "multi" ||
    raw === "publications" ||
    raw === "config" ||
    raw === "zalo_oa" ||
    raw === "zalo_personal" ||
    raw === "facebook_page" ||
    raw === "tiktok"
  ) {
    return raw;
  }
  return "multi";
}

function normalizePlatformParam(raw?: string): PlatformKey {
  if (raw === "zalo_personal" || raw === "facebook_page" || raw === "tiktok" || raw === "zalo_oa") {
    return raw;
  }
  return "zalo_oa";
}

function stateBadgeTone(state: string): "green" | "blue" | "amber" | "red" | "neutral" {
  switch (state) {
    case "published":
    case "manually_shared":
    case "connected":
      return "green";
    case "queued":
    case "publishing":
    case "scheduled":
      return "blue";
    case "queued_in_inbox":
    case "partial":
    case "manual_share_required":
      return "amber";
    case "failed":
    case "reauthorization_required":
      return "red";
    default:
      return "neutral";
  }
}

function stateLabelVi(state: string): string {
  const map: Record<string, string> = {
    draft: "Bản nháp",
    ready: "Sẵn sàng",
    scheduled: "Đã hẹn giờ",
    queued: "Đang xếp hàng đăng",
    publishing: "Đang gửi lên nền tảng",
    published: "Đã đăng thành công",
    queued_in_inbox: "Đã gửi vào hộp thư TikTok",
    partial: "Hoàn tất một phần",
    manual_share_required: "Sẵn sàng quét QR",
    manually_shared: "Đã đăng lên Zalo",
    failed: "Đăng thất bại",
    delete_queued: "Đang gỡ bài",
    deleted: "Đã gỡ",
    cancelled: "Đã hủy",
    connected: "Đang kết nối",
    reauthorization_required: "Cần kết nối lại",
  };
  return map[state] || state;
}

function toLocalIsoWithOffset(localDateTimeValue: string): string {
  const d = new Date(localDateTimeValue);
  if (Number.isNaN(d.getTime())) return localDateTimeValue;
  const tzOffsetMin = -d.getTimezoneOffset();
  const sign = tzOffsetMin >= 0 ? "+" : "-";
  const absMin = Math.abs(tzOffsetMin);
  const hh = String(Math.floor(absMin / 60)).padStart(2, "0");
  const mm = String(absMin % 60).padStart(2, "0");
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(
    d.getHours()
  )}:${pad(d.getMinutes())}:00${sign}${hh}:${mm}`;
}

function toSameOriginSharePath(rawUrl: string): string {
  if (!rawUrl) return "";
  try {
    const parsed = new URL(rawUrl, window.location.origin);
    if (parsed.pathname.startsWith("/api/social/share/")) {
      return `${parsed.pathname}${parsed.search}`;
    }
  } catch {
    // keep rawUrl
  }
  return rawUrl;
}

export function SocialStudioPage() {
  const { platform: rawPlatformParam } = useParams<{ platform: string }>();
  const [searchParams] = useSearchParams();
  const deepLinkPostId = Number(searchParams.get("post_id") || 0);
  const navigate = useNavigate();
  const { toast, confirmAction } = useApp();

  const viewMode: SocialViewMode = resolveViewMode(rawPlatformParam);
  const currentPlatform: PlatformKey = normalizePlatformParam(rawPlatformParam);
  const meta = PLATFORMS[currentPlatform];

  // Capabilities & connected accounts
  const [caps, setCaps] = useState<CapabilitiesEnvelope | null>(null);
  const [allAccounts, setAllAccounts] = useState<SocialAccount[]>([]);
  const [showTechDetails, setShowTechDetails] = useState(false);

  const platformAccounts = useMemo(
    () =>
      currentPlatform === "zalo_personal"
        ? []
        : allAccounts.filter((a) => a.platform === currentPlatform && a.is_active),
    [allAccounts, currentPlatform]
  );

  const [selectedAccountId, setSelectedAccountId] = useState<number>(0);

  useEffect(() => {
    const firstConnected = platformAccounts.find((a) => a.status === "connected");
    if (firstConnected) {
      setSelectedAccountId((prev) =>
        platformAccounts.some((a) => a.id === prev && a.status === "connected")
          ? prev
          : firstConnected.id
      );
    } else {
      setSelectedAccountId(0);
    }
  }, [platformAccounts]);

  // Posts list for this platform
  const [posts, setPosts] = useState<SocialPost[]>([]);
  const [showAllDrafts, setShowAllDrafts] = useState(false);
  const [historyFilter, setHistoryFilter] = useState<"all" | "remote_deleted">("all");
  const [loadingPosts, setLoadingPosts] = useState(true);
  const [historyExpanded, setHistoryExpanded] = useState<boolean>(() => {
    try {
      return window.localStorage.getItem("sota_social_history_expanded") !== "0";
    } catch {
      return true;
    }
  });

  const toggleHistoryExpanded = useCallback(() => {
    setHistoryExpanded((prev) => {
      const next = !prev;
      try {
        window.localStorage.setItem("sota_social_history_expanded", next ? "1" : "0");
      } catch {
        // ignore storage errors
      }
      return next;
    });
  }, []);

  // Active post in composer
  const [selectedPost, setSelectedPost] = useState<SocialPost | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState(""); // Zalo OA summary <= 300
  const [zaloOaStatus, setZaloOaStatus] = useState<"show" | "hide">("show");
  const [zaloOaComment, setZaloOaComment] = useState<"show" | "hide">("show");
  const [bodyText, setBodyText] = useState("");
  const [fbLink, setFbLink] = useState("");
  const [fbPublished, setFbPublished] = useState<boolean>(true);
  const [ttState, setTtState] = useState<TikTokFormState>(() => ({
    ...DEFAULT_TIKTOK_FORM_STATE,
  }));
  const [ttCreatorInfo, setTtCreatorInfo] = useState<TikTokCreatorInfoData | null>(null);
  const [loadingTtCreatorInfo, setLoadingTtCreatorInfo] = useState(false);
  const [ttVideoPreviewSrc, setTtVideoPreviewSrc] = useState<string | null>(null);
  const mediaEditor = useSocialMedia();
  const { items: mediaItems, reset: setMediaItems, busy: uploadingMedia } = mediaEditor;
  const videoEditor = useSocialVideo();
  const [attachmentMode, setAttachmentMode] = useState<SocialAttachmentMode>("images");

  const [working, setWorking] = useState(false);
  const [importingLinkCover, setImportingLinkCover] = useState(false);

  const importLinkCoverImageToZaloOa = useCallback(
    async (
      preview: SocialLinkPreviewData,
      opts?: { fillTitleAndSummary?: boolean; silent?: boolean }
    ): Promise<{ bucket: string; filename: string; media_kind: "image" } | null> => {
      let uploadedItem: { bucket: string; filename: string; media_kind: "image" } | null = null;
      const hasImg = Boolean(
        (preview.local_bucket && preview.local_filename) || preview.image_url
      );
      setImportingLinkCover(true);
      try {
        if (hasImg && mediaItems.filter((m) => m.media_kind === "image").length === 0) {
          const imgEndpoint =
            preview.local_bucket && preview.local_filename
              ? thumbUrl(preview.local_bucket, preview.local_filename, "1280x720x1")
              : `/api/admin/social/link-preview/image?url=${encodeURIComponent(
                  preview.image_url || ""
                )}`;
          const blob = await fetchAuthenticatedBlob(imgEndpoint);
          const ext = blob.type.includes("png")
            ? "png"
            : blob.type.includes("webp")
            ? "webp"
            : "jpg";
          const fd = new FormData();
          fd.append("bucket", "social");
          fd.append(
            "file",
            new File([blob], `zalo-link-cover-${Date.now()}.${ext}`, {
              type: blob.type || "image/jpeg",
            })
          );
          const up = await apiFetch<{ filename: string }>("/api/media/upload", {
            method: "POST",
            body: fd,
          });
          uploadedItem = {
            bucket: "social",
            filename: up.filename,
            media_kind: "image",
          };
          setMediaItems((prev) => [uploadedItem!, ...prev].slice(0, 10));
        }

        if (opts?.fillTitleAndSummary) {
          if (!title.trim() && preview.title) {
            setTitle(preview.title.slice(0, 150));
          }
          if (!description.trim() && preview.description) {
            setDescription(preview.description.slice(0, 300));
          }
        }

        if (!opts?.silent) {
          toast.success(
            opts?.fillTitleAndSummary
              ? "Đã lấy Ảnh bìa 16:9, Tiêu đề và Tóm tắt từ Link vào bài Zalo OA!"
              : "Đã đính kèm Ảnh đại diện từ Link làm Ảnh bìa Zalo OA!"
          );
        }
        return uploadedItem;
      } catch (err) {
        if (!opts?.silent) {
          toast.error(
            err instanceof Error
              ? err.message
              : "Không tải được ảnh đại diện từ Link này"
          );
        }
        return null;
      } finally {
        setImportingLinkCover(false);
      }
    },
    [description, mediaItems, setMediaItems, title, toast]
  );

  const tryAutoAttachZaloLinkCoverIfEmpty = useCallback(async (): Promise<
    Array<{ bucket: string; filename: string; media_kind: "image" | "video" }>
  > => {
    const existingImages = mediaItems.filter((m) => m.media_kind === "image");
    if (existingImages.length > 0) return mediaItems;
    const urlInBody = extractFirstUrlFromMessage(bodyText);
    if (!urlInBody) return mediaItems;
    try {
      const lp = await apiFetch<SocialLinkPreviewData>(
        `/api/admin/social/link-preview?url=${encodeURIComponent(urlInBody)}`
      );
      if (lp?.available && ((lp.local_bucket && lp.local_filename) || lp.image_url)) {
        const imported = await importLinkCoverImageToZaloOa(lp, {
          fillTitleAndSummary: false,
          silent: true,
        });
        if (imported) {
          return [imported, ...mediaItems];
        }
      }
    } catch {
      // fallback to normal validation message below
    }
    return mediaItems;
  }, [bodyText, importLinkCoverImageToZaloOa, mediaItems]);

  // Zalo Personal QR Share state
  const [qrTtlHours, setQrTtlHours] = useState(48);
  const [activeQr, setActiveQr] = useState<SharePackageCreated | null>(null);
  const [qrHistory, setQrHistory] = useState<SharePackageHistoryItem[]>([]);
  const [manualShareOpen, setManualShareOpen] = useState(false);
  const [manualSharerName, setManualSharerName] = useState("");

  // Schedule modal
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [scheduleDt, setScheduleDt] = useState("");

  // AI Modals (tailored specifically to currentPlatform!)
  const [aiCopyOpen, setAiCopyOpen] = useState(false);
  const [aiTopic, setAiTopic] = useState("");
  const [aiTone, setAiTone] = useState("chuyên nghiệp, rõ ràng, thu hút");
  const [generatingCopy, setGeneratingCopy] = useState(false);

  const [aiImageOpen, setAiImageOpen] = useState(false);
  const [aiImagePrompt, setAiImagePrompt] = useState("");
  const [aiAspectRatio, setAiAspectRatio] = useState(meta.defaultAspectRatio);
  const [generatingImage, setGeneratingImage] = useState(false);

  // Account inspection modals
  const [remotePostsModal, setRemotePostsModal] = useState<{
    account: SocialAccount;
    items: Array<Record<string, unknown>>;
  } | null>(null);
  const [creatorInfoModal, setCreatorInfoModal] = useState<{
    account: SocialAccount;
    info: Record<string, unknown>;
  } | null>(null);

  useEffect(() => {
    setAiAspectRatio(meta.defaultAspectRatio);
  }, [meta.defaultAspectRatio]);

  const loadMeta = useCallback(async () => {
    try {
      const [cRes, aRes] = await Promise.all([
        apiFetch<CapabilitiesEnvelope>("/api/admin/social/capabilities"),
        apiFetch<{ items: SocialAccount[] }>("/api/admin/social/accounts"),
      ]);
      setCaps(cRes);
      setAllAccounts(aRes.items || []);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được cấu hình kênh MXH");
    }
  }, [toast]);

  const draftStorageKey = `sota_social_composer_draft_${currentPlatform}`;

  const clearComposerSessionCache = useCallback((plat?: string) => {
    try {
      window.sessionStorage.removeItem(`sota_social_composer_draft_${plat || currentPlatform}`);
    } catch {
      // ignore storage errors
    }
  }, [currentPlatform]);

  const resetToNewComposer = useCallback(
    (opts?: { keepSessionCache?: boolean }) => {
      if (!opts?.keepSessionCache) {
        clearComposerSessionCache();
      }
      setSelectedPost(null);
      setTitle("");
      setDescription("");
      setZaloOaStatus("show");
      setZaloOaComment("show");
      setBodyText("");
      setFbLink("");
      setFbPublished(true);
      setTtState({ ...DEFAULT_TIKTOK_FORM_STATE });
      setTtVideoPreviewSrc(null);
      setMediaItems([]);
      videoEditor.resetVideo(null);
      setAttachmentMode(currentPlatform === "tiktok" ? "video" : "images");
      setActiveQr(null);
      setQrHistory([]);
    },
    [clearComposerSessionCache, currentPlatform, setMediaItems, videoEditor]
  );

  const isPostLockedFn = useCallback((post: SocialPost | null): boolean => {
    if (!post) return false;
    if (post.state === "publishing") return true;
    return post.targets.some(
      (t) =>
        t.platform !== "zalo_personal" &&
        ["publishing", "published", "queued_in_inbox", "delete_queued"].includes(t.state)
    );
  }, []);

  const deriveStudioFormSnapshot = useCallback(
    (post: SocialPost, plat: PlatformKey) => {
      const target = post.targets.find((t) => t.platform === plat);
      const pPayload = target?.platform_payload || {};
      const split = resolveTargetSplitMedia(target, post.media || []);
      const inferredTtMode: SocialAttachmentMode =
        plat === "tiktok" && !split.video && split.images.length === 0
          ? String(pPayload.media_type || "").toUpperCase() === "PHOTO"
            ? "images"
            : "video"
          : split.mode;
      const resolvedBodyText =
        plat === "zalo_oa" && "body_text" in pPayload && typeof pPayload.body_text === "string"
          ? zaloOaHtmlToPlainText(pPayload.body_text)
          : plat === "facebook_page" && "message" in pPayload && typeof pPayload.message === "string"
          ? pPayload.message
          : plat === "tiktok" &&
            inferredTtMode === "images" &&
            typeof pPayload.description === "string"
          ? pPayload.description
          : (plat === "zalo_personal" || plat === "tiktok") &&
            "caption" in pPayload &&
            typeof pPayload.caption === "string"
          ? pPayload.caption
          : String(post.body_text || "");
      return {
        title:
          plat === "tiktok" && inferredTtMode === "video"
            ? ""
            : "title" in pPayload && typeof pPayload.title === "string"
            ? pPayload.title
            : String(post.title || ""),
        description:
          plat === "tiktok"
            ? ""
            : typeof pPayload.description === "string"
            ? pPayload.description
            : "",
        zaloOaStatus: (
          String(pPayload.status || "show").toLowerCase() === "hide"
            ? "hide"
            : "show"
        ) as "show" | "hide",
        zaloOaComment: (
          String(pPayload.comment || "show").toLowerCase() === "hide"
            ? "hide"
            : "show"
        ) as "show" | "hide",
        bodyText: resolvedBodyText,
        fbLink: "link" in pPayload ? String(pPayload.link || "") : "",
        fbPublished: pPayload.published !== false,
        ttState: deriveTikTokFormStateFromTarget(target),
        attachmentMode: inferredTtMode,
        mediaItems: split.images,
        videoItem: split.video,
      };
    },
    []
  );

  const populateComposerFromPost = useCallback(
    (post: SocialPost) => {
      setSelectedPost(post);
      const target = post.targets.find((t) => t.platform === currentPlatform);
      const snap = deriveStudioFormSnapshot(post, currentPlatform);

      setTitle(snap.title);
      setDescription(snap.description);
      setZaloOaStatus(snap.zaloOaStatus);
      setZaloOaComment(snap.zaloOaComment);
      setBodyText(snap.bodyText);
      setFbLink(snap.fbLink);
      setFbPublished(snap.fbPublished);
      setTtState(snap.ttState);
      setAttachmentMode(snap.attachmentMode);
      setMediaItems(snap.mediaItems);
      videoEditor.resetVideo(snap.videoItem);
      if (target && target.social_account_id > 0) {
        setSelectedAccountId(target.social_account_id);
      }
      setActiveQr(null);
      if (currentPlatform === "zalo_personal" && target) {
        apiFetch<{ items: SharePackageHistoryItem[] }>(
          `/api/admin/social/targets/${target.id}/share-packages`
        )
          .then((res) => setQrHistory(res.items || []))
          .catch(() => setQrHistory([]));
      } else {
        setQrHistory([]);
      }
    },
    [currentPlatform, deriveStudioFormSnapshot]
  );

  const loadPosts = useCallback(
    async (
      keepPostId?: number,
      options?: { syncComposer?: boolean }
    ): Promise<SocialPost | null> => {
      const shouldSyncComposer = options?.syncComposer !== false;
      setLoadingPosts(true);
      try {
        const qs = new URLSearchParams({ limit: "30" });
        if (!showAllDrafts) {
          qs.set("platform", currentPlatform);
        }
        const res = await apiFetch<{ items: SocialPost[] }>(
          `/api/admin/social/posts?${qs.toString()}`
        );
        const list = res.items || [];
        setPosts(list);
        if (keepPostId) {
          const matched =
            list.find((p) => p.id === keepPostId) ||
            (await apiFetch<SocialPost>(`/api/admin/social/posts/${keepPostId}`).catch(
              () => null
            ));
          if (matched) {
            if (shouldSyncComposer) {
              populateComposerFromPost(matched);
            } else {
              setSelectedPost(matched);
            }
            return matched;
          }
          return null;
        }
        return null;
      } catch (err) {
        toast.error(err instanceof Error ? err.message : "Không tải được danh sách bài");
        return null;
      } finally {
        setLoadingPosts(false);
      }
    },
    [currentPlatform, showAllDrafts, populateComposerFromPost, toast]
  );

  useEffect(() => {
    void loadMeta();
  }, [loadMeta]);

  const fetchActiveTikTokCreatorInfo = useCallback(
    async (accId: number) => {
      if (accId <= 0) {
        setTtCreatorInfo(null);
        return;
      }
      setLoadingTtCreatorInfo(true);
      try {
        const res = await apiFetch<TikTokCreatorInfoData>(
          `/api/admin/social/accounts/${accId}/creator-info`
        );
        setTtCreatorInfo(res);
      } catch {
        setTtCreatorInfo(null);
      } finally {
        setLoadingTtCreatorInfo(false);
      }
    },
    []
  );

  useEffect(() => {
    if (
      viewMode === "tiktok" &&
      currentPlatform === "tiktok" &&
      selectedAccountId > 0
    ) {
      const acc = platformAccounts.find(
        (a) => a.id === selectedAccountId && a.status === "connected"
      );
      if (acc) {
        void fetchActiveTikTokCreatorInfo(acc.id);
        return;
      }
    }
    setTtCreatorInfo(null);
  }, [viewMode, currentPlatform, selectedAccountId, platformAccounts, fetchActiveTikTokCreatorInfo]);

  // Keep latest callbacks in a ref so route/tab composer restoration depends ONLY on
  // actual navigation primitives (`viewMode`, `currentPlatform`, `deepLinkPostId`, `draftStorageKey`)
  // and never re-triggers or resets `selectedPost` on unrelated renders, filter toggles, or toasts.
  const restoreHelpersRef = useRef({
    loadPosts,
    isPostLockedFn,
    clearComposerSessionCache,
    resetToNewComposer,
    populateComposerFromPost,
  });
  restoreHelpersRef.current = {
    loadPosts,
    isPostLockedFn,
    clearComposerSessionCache,
    resetToNewComposer,
    populateComposerFromPost,
  };

  // Reload only the sidebar list (without resetting or overwriting the active composer)
  // when the user toggles `showAllDrafts` while staying on a platform composer.
  const prevShowAllDraftsRef = useRef(showAllDrafts);
  useEffect(() => {
    if (prevShowAllDraftsRef.current === showAllDrafts) return;
    prevShowAllDraftsRef.current = showAllDrafts;
    if (viewMode === "multi" || viewMode === "publications" || viewMode === "config") {
      return;
    }
    void restoreHelpersRef.current.loadPosts(undefined, { syncComposer: false });
  }, [showAllDrafts, viewMode]);

  // Whenever user switches between Zalo OA / Zalo cá nhân / Facebook Fanpage / TikTok
  // or returns from another page, restore any active working draft for that platform
  // while strictly verifying cached postId against the live DB!
  const restoringRef = useRef(false);
  const lastRestoreContextRef = useRef("");
  useEffect(() => {
    if (viewMode === "multi" || viewMode === "publications" || viewMode === "config") {
      lastRestoreContextRef.current = "";
      return;
    }
    const ctxKey = `${viewMode}|${currentPlatform}|${deepLinkPostId}|${draftStorageKey}`;
    if (lastRestoreContextRef.current === ctxKey) {
      return;
    }
    lastRestoreContextRef.current = ctxKey;

    let cancelled = false;
    restoringRef.current = true;
    restoreHelpersRef.current.resetToNewComposer({ keepSessionCache: true });

    const applyParsedDraftFields = (parsed: Record<string, unknown>) => {
      setTitle(String(parsed.title || ""));
      setDescription(
        typeof parsed.description === "string" ? parsed.description : ""
      );
      setBodyText(String(parsed.bodyText || ""));
      setFbLink(String(parsed.fbLink || ""));
      setFbPublished(parsed.fbPublished !== false);
      setZaloOaStatus(parsed.zaloOaStatus === "hide" ? "hide" : "show");
      setZaloOaComment(parsed.zaloOaComment === "hide" ? "hide" : "show");
      if (parsed.ttState && typeof parsed.ttState === "object") {
        setTtState({
          ...DEFAULT_TIKTOK_FORM_STATE,
          ...(parsed.ttState as Partial<TikTokFormState>),
        });
      }
      if (parsed.attachmentMode === "video" || parsed.attachmentMode === "images") {
        setAttachmentMode(parsed.attachmentMode);
      }
      if (Array.isArray(parsed.mediaItems)) {
        setMediaItems(normalizeMediaItems(parsed.mediaItems));
      }
      if (parsed.videoItem && typeof parsed.videoItem === "object") {
        videoEditor.resetVideo(parsed.videoItem as EditableVideoItem);
      }
    };

    const runRestore = async () => {
      try {
        if (deepLinkPostId > 0) {
          await restoreHelpersRef.current.loadPosts(deepLinkPostId);
          return;
        }
        let parsed: Record<string, unknown> | null = null;
        try {
          const raw = window.sessionStorage.getItem(draftStorageKey);
          if (raw) {
            parsed = JSON.parse(raw) as Record<string, unknown>;
          }
        } catch {
          parsed = null;
        }

        if (!parsed) {
          await restoreHelpersRef.current.loadPosts();
          return;
        }

        const cachedPostId = Number(parsed.postId || 0);
        if (cachedPostId > 0) {
          const matched = await restoreHelpersRef.current.loadPosts(cachedPostId, {
            syncComposer: false,
          });
          if (cancelled) return;
          if (!matched || restoreHelpersRef.current.isPostLockedFn(matched)) {
            restoreHelpersRef.current.clearComposerSessionCache();
            restoreHelpersRef.current.resetToNewComposer();
            return;
          }
          const freshFp = computeSocialPostFingerprint(matched);
          const dbUnchanged =
            !parsed.forceReloadFromDb &&
            typeof parsed.baseFingerprint === "string" &&
            parsed.baseFingerprint === freshFp &&
            String(parsed.baseUpdatedAt || "") === String(matched.updated_at || "");
          if (parsed.isDirty === true && dbUnchanged) {
            setSelectedPost(matched);
            applyParsedDraftFields(parsed);
          } else {
            restoreHelpersRef.current.populateComposerFromPost(matched);
          }
          return;
        }

        const hasUnsavedNewDraft =
          Boolean(String(parsed.title || "").trim()) ||
          Boolean(String(parsed.description || "").trim()) ||
          Boolean(String(parsed.bodyText || "").trim()) ||
          (Array.isArray(parsed.mediaItems) && parsed.mediaItems.length > 0) ||
          Boolean(
            parsed.videoItem &&
              typeof parsed.videoItem === "object" &&
              (parsed.videoItem as Record<string, unknown>).filename
          );
        if (hasUnsavedNewDraft) {
          applyParsedDraftFields(parsed);
          await restoreHelpersRef.current.loadPosts(undefined, {
            syncComposer: false,
          });
          return;
        }

        await restoreHelpersRef.current.loadPosts();
      } finally {
        if (!cancelled) {
          restoringRef.current = false;
        }
      }
    };

    void runRestore();
    return () => {
      cancelled = true;
      if (lastRestoreContextRef.current === ctxKey) {
        lastRestoreContextRef.current = "";
      }
    };
  }, [viewMode, currentPlatform, deepLinkPostId, draftStorageKey]);

  // Current platform target on the selected post (if any)
  const currentTarget: SocialTarget | undefined = useMemo(() => {
    if (!selectedPost) return undefined;
    if (currentPlatform === "zalo_personal") {
      return selectedPost.targets.find((t) => t.platform === "zalo_personal");
    }
    return (
      selectedPost.targets.find(
        (t) =>
          t.platform === currentPlatform &&
          (selectedAccountId <= 0 || t.social_account_id === selectedAccountId)
      ) || selectedPost.targets.find((t) => t.platform === currentPlatform)
    );
  }, [selectedPost, currentPlatform, selectedAccountId]);

  const isPostLocked = useMemo(
    () => isPostLockedFn(selectedPost),
    [isPostLockedFn, selectedPost]
  );

  // Persist working composer text/media in sessionStorage with DB baseline fingerprint & dirty flag
  useEffect(() => {
    if (viewMode === "multi" || viewMode === "publications" || viewMode === "config") return;
    if (restoringRef.current) return;
    try {
      const hasAny =
        Boolean(title.trim()) ||
        Boolean(description.trim()) ||
        Boolean(bodyText.trim()) ||
        mediaItems.length > 0 ||
        Boolean(videoEditor.video);
      if ((!hasAny && !selectedPost) || isPostLocked) {
        window.sessionStorage.removeItem(draftStorageKey);
        return;
      }
      const currentSnapJson = JSON.stringify({
        title,
        description,
        zaloOaStatus,
        zaloOaComment,
        bodyText,
        fbLink,
        fbPublished,
        ttState,
        attachmentMode,
        mediaItems,
        videoItem: videoEditor.video,
      });
      const baseSnapJson = selectedPost
        ? JSON.stringify(deriveStudioFormSnapshot(selectedPost, currentPlatform))
        : "";
      const isDirty = selectedPost ? currentSnapJson !== baseSnapJson : hasAny;
      window.sessionStorage.setItem(
        draftStorageKey,
        JSON.stringify({
          postId: !isPostLocked ? selectedPost?.id || 0 : 0,
          baseUpdatedAt: selectedPost?.updated_at || "",
          baseFingerprint: selectedPost
            ? computeSocialPostFingerprint(selectedPost)
            : "",
          isDirty,
          title,
          description,
          bodyText,
          fbLink,
          fbPublished,
          zaloOaStatus,
          zaloOaComment,
          ttState,
          attachmentMode,
          mediaItems,
          videoItem: videoEditor.video,
        })
      );
    } catch {
      // ignore quota errors
    }
  }, [
    viewMode,
    currentPlatform,
    draftStorageKey,
    selectedPost,
    isPostLocked,
    deriveStudioFormSnapshot,
    title,
    description,
    bodyText,
    fbLink,
    fbPublished,
    zaloOaStatus,
    zaloOaComment,
    ttState,
    attachmentMode,
    mediaItems,
    videoEditor.video,
  ]);

  const submitLockRef = useRef(false);

  const handleDuplicateToNewDraft = () => {
    setSelectedPost(null);
    setActiveQr(null);
    setQrHistory([]);
    toast.info("Đã sao chép nội dung sang khung soạn bài mới — bạn có thể chỉnh sửa và đăng ngay.");
  };

  // Build platform_payload tailored to currentPlatform
  const buildPlatformPayload = (): Record<string, unknown> => {
    if (currentPlatform === "zalo_personal") {
      return {
        caption: bodyText.trim(),
      };
    }
    if (currentPlatform === "zalo_oa") {
      const cleanBody = bodyText.trim();
      const autoTitle = (title.trim() || cleanBody.split("\n")[0] || "").slice(0, 150);
      return {
        title: autoTitle,
        description: description.trim().slice(0, 300),
        body_text: cleanBody,
        status: zaloOaStatus,
        comment: zaloOaComment,
      };
    }
    if (currentPlatform === "facebook_page") {
      const payload: Record<string, unknown> = {
        message: bodyText.trim(),
        published: fbPublished,
      };
      if (fbLink.trim()) payload.link = fbLink.trim();
      return payload;
    }
    // TikTok — strictly isolate VIDEO vs PHOTO and DIRECT_POST vs MEDIA_UPLOAD
    const readyPhotosCount = mediaItems.filter((m) => m.media_kind === "image").length;
    return buildTikTokTargetPayload(
      attachmentMode,
      ttState,
      title,
      bodyText,
      readyPhotosCount,
      ttCreatorInfo
    );
  };

  // Core helper: saves/updates the Post AND attaches/updates the platform Target in 1 step!
  const ensureSavedPostAndTarget = async (opts: {
    requireOAuthAccount: boolean;
    unqueueForDraft?: boolean;
  }): Promise<{ post: SocialPost; target: SocialTarget | null }> => {
    if (uploadingMedia || videoEditor.busy) {
      throw new Error("Vui lòng chờ tải ảnh/video hoàn tất trước khi lưu hoặc đăng.");
    }
    if (
      currentPlatform === "tiktok" &&
      attachmentMode === "images"
        ? !bodyText.trim() && !title.trim()
        : !bodyText.trim()
    ) {
      throw new Error("Vui lòng nhập nội dung bài đăng trước.");
    }

    if (currentPlatform !== "zalo_personal" && opts.requireOAuthAccount && selectedAccountId <= 0) {
      throw new Error(
        `Chưa có tài khoản ${meta.shortLabel} nào được kết nối. Hãy nhấn nút "+ Kết nối ${meta.shortLabel}" ở thanh phía trên (hoặc bấm "Lưu nháp" để lưu trước).`
      );
    }

    if (opts.unqueueForDraft && selectedPost && !isPostLocked) {
      await cancelQueuedJobsForPost(selectedPost.id);
    }

    const effectiveMediaItems =
      currentPlatform === "zalo_oa" &&
      attachmentMode === "images" &&
      mediaItems.filter((m) => m.media_kind === "image").length === 0
        ? await tryAutoAttachZaloLinkCoverIfEmpty()
        : mediaItems;

    const baseFields =
      currentPlatform === "tiktok"
        ? buildTikTokBasePostFields(
            attachmentMode,
            title,
            bodyText,
            effectiveMediaItems,
            videoEditor.video
          )
        : {
            title: title.trim() || null,
            body_text: bodyText.trim(),
            media: buildCombinedMediaPayload(
              attachmentMode,
              effectiveMediaItems,
              videoEditor.video
            ),
          };

    let post: SocialPost;
    if (!selectedPost || isPostLocked) {
      post = await apiFetch<SocialPost>("/api/admin/social/posts", {
        method: "POST",
        json: {
          title: baseFields.title,
          body_text: baseFields.body_text,
          media: baseFields.media,
          state: "draft",
        },
      });
      setSelectedPost(post);
    } else {
      post = await apiFetch<SocialPost>(`/api/admin/social/posts/${selectedPost.id}`, {
        method: "PATCH",
        json: {
          title: baseFields.title,
          body_text: baseFields.body_text,
          media: baseFields.media,
        },
      });
      setSelectedPost(post);
    }

    // Attach or update target for this platform if possible
    const platformPayload = buildPlatformPayload();
    let target: SocialTarget | null = null;

    if (currentPlatform === "zalo_personal") {
      const existing = post.targets.find((t) => t.platform === "zalo_personal");
      if (!existing) {
        target = await apiFetch<SocialTarget>(
          `/api/admin/social/posts/${post.id}/targets`,
          {
            method: "POST",
            json: {
              platform: "zalo_personal",
              social_account_id: 0,
              platform_payload: platformPayload,
            },
          }
        );
      } else if (
        ["manual_share_required", "manually_shared", "draft", "failed"].includes(existing.state)
      ) {
        target = await apiFetch<SocialTarget>(
          `/api/admin/social/targets/${existing.id}`,
          {
            method: "PATCH",
            json: { platform_payload: platformPayload },
          }
        );
      } else {
        target = existing;
      }
    } else {
      const targetAccId = selectedAccountId > 0 ? selectedAccountId : 0;
      const existing =
        post.targets.find(
          (t) => t.platform === currentPlatform && t.social_account_id === targetAccId
        ) ||
        post.targets.find(
          (t) => t.platform === currentPlatform && t.social_account_id === 0
        );
      if (!existing) {
        target = await apiFetch<SocialTarget>(
          `/api/admin/social/posts/${post.id}/targets`,
          {
            method: "POST",
            json: {
              platform: currentPlatform,
              social_account_id: targetAccId,
              platform_payload: platformPayload,
            },
          }
        );
      } else if (["draft", "ready", "failed", "queued"].includes(existing.state)) {
        target = await apiFetch<SocialTarget>(
          `/api/admin/social/targets/${existing.id}`,
          {
            method: "PATCH",
            json: {
              platform_payload: platformPayload,
              social_account_id: targetAccId,
            },
          }
        );
      } else {
        target = existing;
      }
    }

    const refreshedPost = await apiFetch<SocialPost>(`/api/admin/social/posts/${post.id}`);
    invalidateSocialDraftCachesForPost(post.id, "updated", {
      exceptKey: draftStorageKey,
    });
    return { post: refreshedPost, target };
  };

  // Action 1: Save Draft (works on ALL 4 platforms, even before connecting OAuth!)
  const handleSaveDraftOnly = async () => {
    if (submitLockRef.current) return;
    submitLockRef.current = true;
    setWorking(true);
    try {
      const { post } = await ensureSavedPostAndTarget({
        requireOAuthAccount: false,
        unqueueForDraft: true,
      });
      toast.success(`Đã lưu bản nháp ${meta.shortLabel} (#${post.id})`);
      await loadPosts(post.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu bản nháp thất bại");
    } finally {
      submitLockRef.current = false;
      setWorking(false);
    }
  };

  // Action 2 (Zalo cá nhân): 1-Click Save + Create QR Code!
  const handleOneClickZaloQr = async () => {
    if (submitLockRef.current) return;
    if (attachmentMode === "video" && !videoEditor.video) {
      toast.error("Bạn đang chọn mục Video đính kèm nhưng chưa tải tệp video lên. Hãy chọn tệp video hoặc chuyển sang mục Hình ảnh.");
      return;
    }
    submitLockRef.current = true;
    setWorking(true);
    try {
      const saved = await ensureSavedPostAndTarget({ requireOAuthAccount: false });
      const postId = saved.post.id;
      const targetId =
        saved.target?.id ||
        saved.post.targets.find((t) => t.platform === "zalo_personal")?.id;

      if (!targetId || !postId) {
        throw new Error("Không khởi tạo được gói chia sẻ Zalo Cá nhân");
      }

      const pkg = await apiFetch<SharePackageCreated>(
        `/api/admin/social/targets/${targetId}/share-package`,
        {
          method: "POST",
          json: { ttl_hours: qrTtlHours, allow_mobile_confirm: true },
        }
      );
      setActiveQr(pkg);
      toast.success("Đã tạo Mã QR! Hãy dùng điện thoại quét mã bên phải để đăng lên Zalo.");
      await loadPosts(postId);
      setActiveQr(pkg);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tạo được mã QR Zalo");
    } finally {
      submitLockRef.current = false;
      setWorking(false);
    }
  };

  // Action 3 (Zalo OA / Facebook Fanpage / TikTok): 1-Click Save + Publish Now!
  const handleOneClickPublishOAuth = async () => {
    if (submitLockRef.current) return;
    if (uploadingMedia || videoEditor.busy) {
      toast.error("Vui lòng chờ tải ảnh/video hoàn tất trước khi đăng.");
      return;
    }
    if (currentPlatform === "tiktok") {
      const ttErr = validateTikTokBeforePublish({
        attachmentMode,
        tt: ttState,
        photoTitle: title,
        textBody: bodyText,
        imageCount: mediaItems.filter((m) => m.media_kind === "image").length,
        video: videoEditor.video,
        creatorInfo: ttCreatorInfo,
      });
      if (ttErr) {
        toast.error(ttErr);
        return;
      }
    } else if (!bodyText.trim()) {
      toast.error("Vui lòng nhập nội dung bài đăng trước.");
      return;
    }
    if (attachmentMode === "video" && !videoEditor.video) {
      toast.error("Bạn đang chọn mục Video đính kèm nhưng chưa tải tệp video lên. Hãy chọn tệp video hoặc chuyển sang mục Hình ảnh.");
      return;
    }
    const isVideoMode = attachmentMode === "video" && Boolean(videoEditor.video);
    if (isVideoMode && videoEditor.video) {
      const preflight = evaluateVideoChannelsPreflight(videoEditor.video, [
        currentPlatform,
      ]);
      const blocked = preflight.find((p) => !p.supported);
      if (blocked) {
        toast.error(`${blocked.label}: ${blocked.reason}`);
        return;
      }
    }
    if (currentPlatform === "zalo_oa") {
      if (!title.trim()) {
        toast.error("Bài viết Zalo OA cần nhập Tiêu đề (tối đa 150 ký tự).");
        return;
      }
      if (!description.trim()) {
        toast.error(ZALO_OA_SUMMARY_REQUIRED_MSG);
        return;
      }
      const resolvedZaloMedia = !isVideoMode
        ? await tryAutoAttachZaloLinkCoverIfEmpty()
        : mediaItems;
      if (!isVideoMode && resolvedZaloMedia.filter((m) => m.media_kind === "image").length === 0) {
        toast.error("Bài viết Zalo OA bắt buộc đính kèm ít nhất 1 ảnh làm Ảnh bìa (hoặc chọn đăng Video kèm ảnh bìa).");
        return;
      }
    }
    if (currentPlatform === "tiktok" && !isVideoMode && mediaItems.length === 0) {
      toast.error("Kênh TikTok bắt buộc đính kèm Video hoặc Hình ảnh.");
      return;
    }

    const acc = platformAccounts.find((a) => a.id === selectedAccountId);
    if (!acc) {
      toast.error(
        `Vui lòng kết nối tài khoản ${meta.shortLabel} ở thanh phía trên trước khi đăng trực tiếp (hoặc bấm "Lưu nháp" để lưu lại).`
      );
      return;
    }

    const isZaloHidden = currentPlatform === "zalo_oa" && zaloOaStatus === "hide";
    const isFbHidden = currentPlatform === "facebook_page" && !fbPublished;
    const ok = await confirmAction({
      title: isZaloHidden
        ? "Xác nhận Đăng ẩn lên Zalo OA"
        : isFbHidden
          ? "Xác nhận Đăng ẩn (Chỉ Admin thấy) lên Fanpage"
          : `Xác nhận xuất bản lên ${meta.shortLabel}`,
      description: isZaloHidden
        ? `Bài viết sẽ được gửi lên "${acc.display_name}" ở trạng thái ĐĂNG ẨN (chưa hiển thị công khai với người quan tâm OA — bạn có thể bật xuất bản sau bất kỳ lúc nào).`
        : isFbHidden
          ? `Bài viết sẽ được gửi lên Fanpage "${acc.display_name}" ở chế độ ĐĂNG ẨN / NỘI BỘ ADMIN (khách ngoài không nhìn thấy trên bảng tin; bạn có thể bật Công khai sau bất kỳ lúc nào).`
          : currentPlatform === "zalo_oa"
            ? `Bài viết sẽ được gửi lên "${acc.display_name}" và XUẤT BẢN CÔNG KHAI NGAY cho người quan tâm Zalo OA.`
            : currentPlatform === "facebook_page"
              ? `Bài viết sẽ được gửi lên Fanpage "${acc.display_name}" ở chế độ CÔNG KHAI.`
              : `Bài viết sẽ được gửi lên kênh "${acc.display_name}" qua hàng đợi xử lý nền.`,
      confirmLabel:
        currentPlatform === "tiktok" && ttState.postMode === "MEDIA_UPLOAD"
          ? "Gửi vào TikTok Inbox"
          : isZaloHidden
            ? "Đăng ẩn lên Zalo OA"
            : isFbHidden
              ? "Đăng ẩn lên Fanpage"
              : currentPlatform === "zalo_oa"
                ? "Xuất bản luôn lên Zalo OA"
                : currentPlatform === "facebook_page"
                  ? "Đăng công khai lên Fanpage"
                  : `Đăng lên ${meta.shortLabel}`,
    });
    if (!ok) return;
    if (submitLockRef.current) return;
    submitLockRef.current = true;
    setWorking(true);
    try {
      const { post, target } = await ensureSavedPostAndTarget({
        requireOAuthAccount: true,
      });
      if (!target) throw new Error("Không gắn được tài khoản đích.");

      const res = await apiFetch<{ job_id: number }>(
        `/api/admin/social/targets/${target.id}/publish`,
        { method: "POST", json: { confirmed: true } }
      );
      invalidateSocialDraftCachesForPost(post.id, "dispatched");
      toast.success(`Đã xếp hàng đăng lên ${acc.display_name} (Job #${res.job_id})`);
      await loadPosts(post.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể đăng bài");
    } finally {
      submitLockRef.current = false;
      setWorking(false);
    }
  };

  // Action 4: 1-Click Save + Schedule!
  const handleConfirmSchedule = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scheduleDt || submitLockRef.current) return;
    if (uploadingMedia || videoEditor.busy) {
      toast.error("Vui lòng chờ tải ảnh/video hoàn tất trước khi hẹn giờ.");
      return;
    }
    if (currentPlatform === "tiktok") {
      const ttErr = validateTikTokBeforePublish({
        attachmentMode,
        tt: ttState,
        photoTitle: title,
        textBody: bodyText,
        imageCount: mediaItems.filter((m) => m.media_kind === "image").length,
        video: videoEditor.video,
        creatorInfo: ttCreatorInfo,
      });
      if (ttErr) {
        toast.error(ttErr);
        return;
      }
    } else if (!bodyText.trim()) {
      toast.error("Vui lòng nhập nội dung bài đăng trước khi hẹn giờ.");
      return;
    }
    if (attachmentMode === "video" && !videoEditor.video) {
      toast.error("Bạn đang chọn mục Video đính kèm nhưng chưa tải tệp video lên. Hãy chọn tệp video hoặc chuyển sang mục Hình ảnh.");
      return;
    }
    const isVideoMode = attachmentMode === "video" && Boolean(videoEditor.video);
    if (isVideoMode && videoEditor.video) {
      const preflight = evaluateVideoChannelsPreflight(videoEditor.video, [
        currentPlatform,
      ]);
      const blocked = preflight.find((p) => !p.supported);
      if (blocked) {
        toast.error(`${blocked.label}: ${blocked.reason}`);
        return;
      }
    }
    if (currentPlatform === "zalo_oa") {
      if (!title.trim()) {
        toast.error("Bài viết Zalo OA cần nhập Tiêu đề (tối đa 150 ký tự).");
        return;
      }
      if (!description.trim()) {
        toast.error(ZALO_OA_SUMMARY_REQUIRED_MSG);
        return;
      }
      const resolvedZaloMedia = !isVideoMode
        ? await tryAutoAttachZaloLinkCoverIfEmpty()
        : mediaItems;
      if (!isVideoMode && resolvedZaloMedia.filter((m) => m.media_kind === "image").length === 0) {
        toast.error("Bài viết Zalo OA bắt buộc đính kèm ít nhất 1 ảnh làm Ảnh bìa (hoặc chọn đăng Video kèm ảnh bìa).");
        return;
      }
    }
    if (currentPlatform === "tiktok" && !isVideoMode && mediaItems.length === 0) {
      toast.error("Kênh TikTok bắt buộc đính kèm Video hoặc Hình ảnh.");
      return;
    }
    submitLockRef.current = true;
    setWorking(true);
    try {
      const { post, target } = await ensureSavedPostAndTarget({ requireOAuthAccount: true });
      const isoWithOffset = toLocalIsoWithOffset(scheduleDt);
      await apiFetch(`/api/admin/social/posts/${post.id}/schedule`, {
        method: "POST",
        json: {
          scheduled_at: isoWithOffset,
          confirmed: true,
          ...(target ? { target_ids: [target.id] } : {}),
        },
      });
      invalidateSocialDraftCachesForPost(post.id, "updated", {
        exceptKey: draftStorageKey,
      });
      toast.success(`Đã hẹn giờ đăng ${meta.shortLabel} thành công!`);
      setScheduleOpen(false);
      await loadPosts(post.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Hẹn giờ thất bại");
    } finally {
      submitLockRef.current = false;
      setWorking(false);
    }
  };

  // Remote edit for an already-published OAuth target
  const handleRemoteUpdatePublished = async () => {
    if (!selectedPost || !currentTarget || submitLockRef.current) return;
    if (uploadingMedia || videoEditor.busy) {
      toast.error("Vui lòng chờ tải ảnh/video hoàn tất trước khi cập nhật.");
      return;
    }
    if (!bodyText.trim()) {
      toast.error("Nội dung bài viết không được để trống.");
      return;
    }
    if (currentPlatform === "zalo_oa" && !description.trim()) {
      toast.error(ZALO_OA_SUMMARY_REQUIRED_MSG);
      return;
    }

    const currentCombinedMedia = buildCombinedMediaPayload(
      attachmentMode,
      mediaItems,
      videoEditor.video
    );
    const baselineSplit = resolveTargetSplitMedia(currentTarget, selectedPost.media || []);
    const baselineCombinedMedia = buildCombinedMediaPayload(
      baselineSplit.mode,
      baselineSplit.images,
      baselineSplit.video
    );
    const sigOf = (arr: typeof currentCombinedMedia) =>
      JSON.stringify(arr.map((m) => `${m.bucket}/${m.filename}/${m.role || ""}`));

    if (currentPlatform === "facebook_page" && sigOf(currentCombinedMedia) !== sigOf(baselineCombinedMedia)) {
      toast.error(
        "Meta Graph API chỉ cho phép sửa nội dung chữ của bài Facebook Fanpage đã đăng, không cho phép đổi ảnh/video từ xa. Hãy bấm 'Tạo bản sao mới' để đăng bài mới với bộ media mới."
      );
      return;
    }

    if (currentPlatform === "zalo_oa") {
      const oldVid = baselineCombinedMedia
        .filter((m) => /\.(mp4|mov|webm)$/i.test(m.filename))
        .map((m) => `${m.bucket}/${m.filename}`);
      const newVid = currentCombinedMedia
        .filter((m) => /\.(mp4|mov|webm)$/i.test(m.filename))
        .map((m) => `${m.bucket}/${m.filename}`);
      if (JSON.stringify(oldVid) !== JSON.stringify(newVid)) {
        toast.error(
          "Zalo OA không hỗ trợ thay đổi tệp video gốc hoặc đổi giữa bài Ảnh và bài Video trên bài đã xuất bản. Hãy bấm 'Tạo bản sao mới' để đăng bài mới."
        );
        return;
      }
      if (attachmentMode === "video" && videoEditor.video) {
        const preflight = evaluateVideoChannelsPreflight(videoEditor.video, ["zalo_oa"]);
        const blocked = preflight.find((p) => !p.supported);
        if (blocked) {
          toast.error(`${blocked.label}: ${blocked.reason}`);
          return;
        }
      } else if (currentCombinedMedia.length === 0) {
        toast.error("Bài viết Zalo OA bắt buộc có ít nhất 1 ảnh bìa.");
        return;
      }
    }

    const editPayload: Record<string, unknown> = {
      ...buildPlatformPayload(),
      ...(currentPlatform === "zalo_oa" ? { media: currentCombinedMedia } : {}),
    };

    submitLockRef.current = true;
    setWorking(true);
    try {
      const res = await apiFetch<{ job_id: number }>(
        `/api/admin/social/targets/${currentTarget.id}/edit`,
        {
          method: "POST",
          json: {
            confirmed: true,
            platform_payload: editPayload,
            ...(currentTarget.target_version
              ? { expected_target_version: currentTarget.target_version }
              : {}),
          },
        }
      );
      invalidateSocialDraftCachesForPost(selectedPost.id, "dispatched");
      toast.success(`Đã gửi lệnh cập nhật bài đã đăng (Job #${res.job_id})`);
      await loadPosts(selectedPost.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Cập nhật bài từ xa thất bại");
    } finally {
      submitLockRef.current = false;
      setWorking(false);
    }
  };

  // AI Copy tailored ONLY to currentPlatform (works even before manually saving a draft!)
  const handleGeneratePlatformAiCopy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiTopic.trim()) return;
    setGeneratingCopy(true);
    try {
      // If we already have a saved post, use /api/admin/social/posts/{id}/generate-copy for platform-specific schema;
      // otherwise create a quick draft or call it seamlessly!
      let postId = selectedPost?.id;
      const hasQueuedTarget = Boolean(
        selectedPost &&
          (selectedPost.state === "scheduled" ||
            selectedPost.targets.some((t) => t.state === "queued"))
      );
      if (!postId || isPostLocked || hasQueuedTarget) {
        const created = await apiFetch<SocialPost>("/api/admin/social/posts", {
          method: "POST",
          json: {
            title: title.trim() || aiTopic.trim().slice(0, 140),
            body_text: bodyText.trim() || aiTopic.trim(),
            media: buildCombinedMediaPayload(attachmentMode, mediaItems, videoEditor.video),
            state: "draft",
          },
        });
        postId = created.id;
        setSelectedPost(created);
      }

      const res = await apiFetch<{
        suggestions: Record<
          string,
          {
            title?: string | null;
            description?: string | null;
            caption: string;
            hashtags: string[];
            warnings: string[];
          }
        >;
      }>(`/api/admin/social/posts/${postId}/generate-copy`, {
        method: "POST",
        json: {
          topic: aiTopic.trim(),
          tone: aiTone.trim(),
          language: "vi",
          source_body: bodyText.trim() || undefined,
          platforms: [currentPlatform],
        },
      });

      const sug = res.suggestions?.[currentPlatform];
      if (sug) {
        const nextTitle = sug.title
          ? sug.title.slice(0, currentPlatform === "tiktok" ? 90 : 150)
          : title;
        const captionLower = (sug.caption || "").toLowerCase();
        const extraTags = (sug.hashtags || []).filter(
          (tag) => tag && !captionLower.includes(tag.toLowerCase())
        );
        const tagText = extraTags.length > 0 ? `\n\n${extraTags.join(" ")}` : "";
        const nextBody = `${sug.caption}${tagText}`;

        setTitle(nextTitle);
        setBodyText(nextBody);

        // Immediately save the AI-generated draft text into DB (state remains 'draft', never auto-publishes!)
        // F4 invariant: never auto-generate or auto-fill `description` via AI or `nextBody`.
        const updatedDraft = await apiFetch<SocialPost>(`/api/admin/social/posts/${postId}`, {
          method: "PATCH",
          json: {
            title: nextTitle.trim() || null,
            body_text: nextBody.trim(),
            media: buildCombinedMediaPayload(attachmentMode, mediaItems, videoEditor.video),
          },
        });

        let draftPayload: Record<string, unknown> = {};
        if (currentPlatform === "zalo_personal") {
          draftPayload = { caption: nextBody.trim() };
        } else if (currentPlatform === "zalo_oa") {
          draftPayload = {
            title: (nextTitle.trim() || nextBody.trim().split("\n")[0] || "").slice(0, 150),
            description: description.trim().slice(0, 300),
            body_text: nextBody.trim(),
            status: zaloOaStatus,
            comment: zaloOaComment,
          };
        } else if (currentPlatform === "facebook_page") {
          draftPayload = {
            message: nextBody.trim(),
            published: fbPublished,
            ...(fbLink.trim() ? { link: fbLink.trim() } : {}),
          };
        } else {
          draftPayload = buildTikTokTargetPayload(
            attachmentMode,
            ttState,
            nextTitle,
            nextBody,
            mediaItems.filter((m) => m.media_kind === "image").length,
            ttCreatorInfo
          );
        }

        const existingTarget = updatedDraft.targets.find((t) => t.platform === currentPlatform);
        if (
          existingTarget &&
          ["draft", "ready", "failed", "manual_share_required"].includes(existingTarget.state)
        ) {
          await apiFetch(`/api/admin/social/targets/${existingTarget.id}`, {
            method: "PATCH",
            json: { platform_payload: draftPayload },
          }).catch(() => {});
        } else if (!existingTarget) {
          await apiFetch(`/api/admin/social/posts/${postId}/targets`, {
            method: "POST",
            json: {
              platform: currentPlatform,
              social_account_id: currentPlatform === "zalo_personal" ? 0 : selectedAccountId || 0,
              platform_payload: draftPayload,
            },
          }).catch(() => {});
        }

        invalidateSocialDraftCachesForPost(postId, "updated", {
          exceptKey: draftStorageKey,
        });
        toast.success(`AI đã soạn và lưu nháp chuẩn ${meta.shortLabel} — hãy kiểm tra lại trước khi đăng!`);
        setAiCopyOpen(false);
        void loadPosts(postId);
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không gọi được AI soạn nội dung");
    } finally {
      setGeneratingCopy(false);
    }
  };

  // AI Real Image Generator (auto-creates draft if needed so it never blocks the user!)
  const handleGeneratePlatformAiImage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiImagePrompt.trim()) return;
    setGeneratingImage(true);
    try {
      let postId = selectedPost?.id;
      const hasQueuedTarget = Boolean(
        selectedPost &&
          (selectedPost.state === "scheduled" ||
            selectedPost.targets.some((t) => t.state === "queued"))
      );
      if (!postId || isPostLocked || hasQueuedTarget) {
        const created = await apiFetch<SocialPost>("/api/admin/social/posts", {
          method: "POST",
          json: {
            title: title.trim() || null,
            body_text: bodyText.trim() || aiImagePrompt.trim(),
            media: buildCombinedMediaPayload("images", mediaItems, null),
            state: "draft",
          },
        });
        postId = created.id;
        setSelectedPost(created);
      }

      const res = await apiFetch<{
        media: { bucket: string; filename: string };
      }>(`/api/admin/social/posts/${postId}/generate-image`, {
        method: "POST",
        json: {
          prompt: aiImagePrompt.trim(),
          aspect_ratio: aiAspectRatio,
          attach_to_post: true,
        },
      });
      setAttachmentMode("images");
      setMediaItems((prev) =>
        [
          ...prev,
          {
            bucket: res.media.bucket,
            filename: res.media.filename,
            media_kind: "image" as const,
          },
        ].slice(0, currentPlatform === "tiktok" ? 35 : 10)
      );
      invalidateSocialDraftCachesForPost(postId, "updated", {
        exceptKey: draftStorageKey,
      });
      toast.success("AI đã sinh ảnh thật và đính kèm vào bài viết!");
      setAiImageOpen(false);
      setAiImagePrompt("");
      void loadPosts(postId);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể sinh ảnh AI");
    } finally {
      setGeneratingImage(false);
    }
  };

  // Target & Post management actions
  const handleDeletePost = async (postId: number) => {
    const postObj = posts.find((item) => item.id === postId) || (selectedPost?.id === postId ? selectedPost : null);
    const remotePublished = (postObj?.targets || []).filter(
      (t) => t.platform !== "zalo_personal" && t.state === "published"
    );
    const ok = await confirmAction({
      title: `Xóa bài viết #${postId}`,
      description:
        remotePublished.length > 0
          ? "Bài viết này đã đăng lên kênh mạng xã hội. Hệ thống sẽ gửi lệnh gỡ bài qua API (nếu kênh hỗ trợ) và xóa khỏi danh sách."
          : "Bài nháp sẽ được xóa và thu hồi mã QR/lịch hẹn chưa chạy.",
      confirmLabel: "Xóa bài",
      danger: true,
    });
    if (!ok) return;
    try {
      for (const t of remotePublished) {
        try {
          const delJob = await apiFetch<{ job_id: number; already_deleted?: boolean }>(
            `/api/admin/social/targets/${t.id}/delete`,
            { method: "POST", json: { confirmed: true } }
          );
          if (delJob.job_id > 0) {
            for (let i = 0; i < 12; i += 1) {
              await new Promise((r) => window.setTimeout(r, 650));
              const jobInfo = await apiFetch<{ state: string }>(
                `/api/admin/social/jobs/${delJob.job_id}`
              );
              if (!["queued", "running"].includes(jobInfo.state)) break;
            }
          }
        } catch (tErr) {
          if (
            !(
              tErr instanceof ApiError &&
              (tErr.code === "manual_required" ||
                tErr.code === "unsupported" ||
                tErr.code === "target_not_published")
            )
          ) {
            throw tErr;
          }
        }
      }
      await apiFetch(`/api/admin/social/posts/${postId}?force_local=true`, { method: "DELETE" });
      invalidateSocialDraftCachesForPost(postId, "deleted");
      toast.success("Đã xóa bài viết");
      if (selectedPost?.id === postId) resetToNewComposer();
      void loadPosts();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xóa được bài viết");
    }
  };

  const handleMarkManuallyShared = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!currentTarget || !selectedPost) return;
    try {
      await apiFetch(
        `/api/admin/social/targets/${currentTarget.id}/mark-manually-shared`,
        {
          method: "POST",
          json: {
            confirmed: true,
            sharer_label: manualSharerName.trim() || undefined,
          },
        }
      );
      toast.success("Đã ghi nhận bài viết đã được chia sẻ lên Zalo Cá nhân!");
      setManualShareOpen(false);
      setManualSharerName("");
      await loadPosts(selectedPost.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Xác nhận thất bại");
    }
  };

  const handleRevokeQr = async (packageId: number) => {
    if (!currentTarget) return;
    try {
      await apiFetch(`/api/admin/social/share-packages/${packageId}`, {
        method: "DELETE",
      });
      if (activeQr?.package_id === packageId) setActiveQr(null);
      toast.success("Đã thu hồi mã QR");
      const res = await apiFetch<{ items: SharePackageHistoryItem[] }>(
        `/api/admin/social/targets/${currentTarget.id}/share-packages`
      );
      setQrHistory(res.items || []);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thu hồi được QR");
    }
  };

  const handleSyncStatus = async (targetId: number) => {
    const targetObj = selectedPost?.targets.find((t) => t.id === targetId);
    if (selectedPost) {
      const currentSnapJson = JSON.stringify({
        title,
        description,
        zaloOaStatus,
        zaloOaComment,
        bodyText,
        fbLink,
        fbPublished,
        ttState,
        attachmentMode,
        mediaItems,
        videoItem: videoEditor.video,
      });
      const baseSnapJson = JSON.stringify(
        deriveStudioFormSnapshot(selectedPost, currentPlatform)
      );
      if (currentSnapJson !== baseSnapJson) {
        const ok = await confirmAction({
          title: "Có chỉnh sửa cục bộ chưa lưu",
          description:
            "Bạn đang có thay đổi chưa lưu trên khung soạn. Đồng bộ từ xa sẽ lấy nội dung thật trên nền tảng làm nguồn chính và ghi đè bản gõ dở. Tiếp tục đồng bộ?",
          confirmLabel: "Đồng bộ & ghi đè",
          danger: true,
        });
        if (!ok) return;
      }
    }
    try {
      const res = await apiFetch<{
        sync_summary?: {
          outcome: "updated" | "unchanged" | "remote_deleted";
          changed_fields: string[];
        };
      }>(`/api/admin/social/targets/${targetId}/sync-status`, {
        method: "POST",
        json: targetObj?.target_version
          ? { expected_target_version: targetObj.target_version }
          : {},
      });
      if (selectedPost) {
        invalidateSocialDraftCachesForPost(selectedPost.id, "updated");
      }
      if (res.sync_summary?.outcome === "remote_deleted") {
        const postIdToClean = selectedPost?.id || targetObj?.post_id;
        if (selectedPost) await loadPosts(selectedPost.id);
        const wantPurge = await confirmAction({
          title: `Bài đăng${postIdToClean ? ` #${postIdToClean}` : ""} không còn trên ${meta.shortLabel}`,
          description: `Đồng bộ phát hiện bài đăng này đã bị xóa trực tiếp trên ${meta.shortLabel}.\n\nBạn có muốn xóa hẳn bản ghi bài viết này khỏi Sota ngay bây giờ không?\n(Nếu bấm Hủy, bài sẽ nằm trong bộ lọc "Không còn trên MXH" ở danh sách bên phải để bạn kiểm tra hoặc xóa sau).`,
          confirmLabel: "Xóa khỏi Sota ngay",
          danger: true,
        });
        if (wantPurge) {
          try {
            await apiFetch(`/api/admin/social/targets/${targetId}?force_local=true`, {
              method: "DELETE",
            });
            if (postIdToClean) {
              invalidateSocialDraftCachesForPost(postIdToClean, "deleted");
            }
            toast.success("Đã xóa bản ghi bài viết khỏi Sota.");
            resetToNewComposer();
            await loadPosts();
          } catch (delErr) {
            toast.error(
              delErr instanceof Error ? delErr.message : "Không thể xóa bản ghi khỏi Sota"
            );
          }
        } else {
          toast.info(
            `Bài không còn trên ${meta.shortLabel} — đã chuyển vào bộ lọc "Không còn trên MXH".`
          );
        }
        return;
      } else if (
        res.sync_summary?.outcome === "updated" &&
        res.sync_summary.changed_fields.length > 0
      ) {
        toast.success(
          `Đã đồng bộ thay đổi từ nền tảng: [${res.sync_summary.changed_fields.join(", ")}]`
        );
      } else {
        toast.success("Đã đồng bộ: nội dung khớp bản mới nhất trên nền tảng");
      }
      if (selectedPost) await loadPosts(selectedPost.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Đồng bộ thất bại");
    }
  };

  const handleRetryTarget = async (targetId: number) => {
    try {
      const res = await apiFetch<{ job_id: number }>(
        `/api/admin/social/targets/${targetId}/retry`,
        { method: "POST", json: { confirmed: true } }
      );
      toast.success(`Đã gửi lệnh thử lại (Job #${res.job_id})`);
      if (selectedPost) await loadPosts(selectedPost.id);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể thử lại");
    }
  };

  const handleRemoteDeleteTarget = async (targetId: number) => {
    const ok = await confirmAction({
      title: `Gỡ bài đã đăng trên ${meta.shortLabel}`,
      description:
        "Hệ thống sẽ gọi API gỡ bài chính thức nếu nền tảng cấp quyền, hoặc giữ link để bạn mở trang quản trị nền tảng gỡ thủ công.",
      confirmLabel: "Gỡ bài",
      danger: true,
    });
    if (!ok) return;
    try {
      const res = await apiFetch<{ job_id: number }>(
        `/api/admin/social/targets/${targetId}/delete`,
        { method: "POST", json: { confirmed: true } }
      );
      toast.success(`Đã xếp hàng gỡ bài (Job #${res.job_id})`);
      if (selectedPost) await loadPosts(selectedPost.id);
    } catch (err) {
      if (err instanceof ApiError && err.code === "manual_required") {
        toast.info(err.message);
      } else {
        toast.error(err instanceof Error ? err.message : "Không thể gỡ bài qua API");
      }
    }
  };

  // OAuth connection helpers for currentPlatform
  const handleConnectOAuth = async () => {
    try {
      const res = await apiFetch<{ authorization_url: string }>(
        `/api/admin/social/oauth/${currentPlatform}/start`,
        { method: "POST", json: {} }
      );
      window.open(res.authorization_url, "_blank", "noopener,noreferrer");
      toast.info(`Đã mở cửa sổ ủy quyền ${meta.shortLabel} trong tab mới`);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không mở được kết nối OAuth");
    }
  };

  const handleRefreshAccount = async (accId: number) => {
    try {
      await apiFetch(`/api/admin/social/accounts/${accId}/refresh-capabilities`, {
        method: "POST",
      });
      toast.success("Đã làm mới token & quyền tài khoản");
      await loadMeta();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Làm mới thất bại");
    }
  };

  const handleDisconnectAccount = async (acc: SocialAccount) => {
    const ok = await confirmAction({
      title: `Ngắt kết nối ${acc.display_name}`,
      description: "Token lưu trữ sẽ bị xóa ngay khỏi hệ thống.",
      confirmLabel: "Ngắt kết nối",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/admin/social/accounts/${acc.id}`, { method: "DELETE" });
      toast.success("Đã ngắt kết nối kênh");
      await loadMeta();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Ngắt kết nối thất bại");
    }
  };

  const handleViewRemotePosts = async (acc: SocialAccount) => {
    try {
      const res = await apiFetch<{ items?: Array<Record<string, unknown>> }>(
        `/api/admin/social/accounts/${acc.id}/remote-posts?limit=10`
      );
      setRemotePostsModal({ account: acc, items: res.items || [] });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đọc được danh sách bài trên kênh");
    }
  };

  const handleViewTikTokCreatorInfo = async (acc: SocialAccount) => {
    try {
      const res = await apiFetch<Record<string, unknown>>(
        `/api/admin/social/accounts/${acc.id}/creator-info`
      );
      setCreatorInfoModal({ account: acc, info: res });
      await loadMeta();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không đọc được Creator Info");
    }
  };

  const currentCap = caps?.platforms?.[currentPlatform];
  const selectedPlatformAccount = useMemo(
    () => platformAccounts.find((a) => a.id === selectedAccountId),
    [platformAccounts, selectedAccountId]
  );
  const tiktokDirectGateError = useMemo(() => {
    if (currentPlatform !== "tiktok" || ttState.postMode !== "DIRECT_POST") {
      return null;
    }
    if (!ttState.privacyLevel) {
      return "Vui lòng chọn Quyền riêng tư TikTok trước khi bấm Đăng trực tiếp hoặc Hẹn giờ.";
    }
    if (
      ttState.commercialDisclosure &&
      !ttState.brandOrganicToggle &&
      !ttState.brandContentToggle
    ) {
      return "Vui lòng tích chọn ít nhất 1 mục trong Khai báo nội dung thương mại.";
    }
    if (
      ttState.commercialDisclosure &&
      ttState.brandContentToggle &&
      ttState.privacyLevel === "SELF_ONLY"
    ) {
      return "Nội dung có tài trợ không được để chế độ Chỉ mình tôi (SELF_ONLY).";
    }
    return null;
  }, [currentPlatform, ttState]);

  const topNavBar = (
    <div className="inline-flex flex-wrap items-center gap-1.5 rounded-2xl border border-sky-100 bg-white p-1.5 shadow-2xs">
      <button
        type="button"
        onClick={() => navigate("/social/multi")}
        className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-extrabold transition ${
          viewMode === "multi"
            ? "bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] text-white shadow-xs"
            : "text-slate-600 hover:bg-sky-50 hover:text-slate-900"
        }`}
      >
        <Layers className="w-4 h-4" />
        Đăng bài chung
      </button>

      <button
        type="button"
        onClick={() => navigate("/social/publications")}
        className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-extrabold transition ${
          viewMode === "publications"
            ? "bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] text-white shadow-xs"
            : "text-slate-600 hover:bg-sky-50 hover:text-slate-900"
        }`}
      >
        <ClipboardList className="w-4 h-4" />
        Quản lý bài đã đăng
      </button>

      {PLATFORM_ORDER.map((pKey) => {
        const pMeta = PLATFORMS[pKey];
        const active = viewMode === pKey;
        return (
          <button
            key={pKey}
            type="button"
            onClick={() => navigate(`/social/${pKey}`)}
            className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-1.5 text-xs font-extrabold transition ${
              active
                ? "bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] text-white shadow-xs"
                : "text-slate-600 hover:bg-sky-50 hover:text-slate-900"
            }`}
          >
            <PlatformBrandLogo platform={pKey} size={22} />
            {pMeta.shortLabel}
          </button>
        );
      })}

      <button
        type="button"
        onClick={() => navigate("/social/config")}
        className={`inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-xs font-extrabold transition ${
          viewMode === "config"
            ? "bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] text-white shadow-xs"
            : "text-slate-600 hover:bg-sky-50 hover:text-slate-900"
        }`}
      >
        <KeyRound className="w-4 h-4" />
        Cấu hình API & Token
      </button>
    </div>
  );

  if (viewMode === "multi") {
    return (
      <div className="space-y-4">
        <div>
          {topNavBar}
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 mt-3">
            Đăng bài chung Đa kênh
          </h1>
        </div>
        <SocialMultiPostView accounts={allAccounts} onRefreshAccounts={loadMeta} />
      </div>
    );
  }

  if (viewMode === "publications") {
    return (
      <div className="space-y-4">
        <div>
          {topNavBar}
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 mt-3">
            Quản lý bài đã đăng
          </h1>
        </div>
        <SocialPublicationsManagerView accounts={allAccounts} />
      </div>
    );
  }

  if (viewMode === "config") {
    return (
      <div className="space-y-4">
        <div>
          {topNavBar}
          <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 mt-3">
            Cấu hình API & Token
          </h1>
        </div>
        <SocialApiConfigView accounts={allAccounts} onRefreshAll={loadMeta} />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {/* 1. Switcher Pills & Clean Header */}
      <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-3">
        <div>
          {topNavBar}

          <div className="flex items-center gap-3 mt-3">
            <PlatformBrandLogo platform={currentPlatform} size={38} />
            <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900">
              {meta.fullTitle}
            </h1>
          </div>
        </div>

        <button
          type="button"
          onClick={() => resetToNewComposer()}
          className="self-start lg:self-center inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-4 py-2.5 text-xs sm:text-sm font-bold text-white shadow-xs hover:from-[#0369A1] hover:to-[#0284C7]"
        >
          <Plus className="w-4 h-4" /> Bài mới
        </button>
      </div>

      {/* 2. Platform Connection Bar */}
      {currentPlatform !== "zalo_personal" && (
        <div className="rounded-2xl border border-sky-100 bg-white px-4 py-3 shadow-2xs space-y-2.5">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="text-xs font-bold text-slate-600">
                Tài khoản {meta.shortLabel}:
              </span>

              {platformAccounts.length === 0 ? (
                <Badge tone="amber">Chưa kết nối tài khoản {meta.shortLabel}</Badge>
              ) : (
                <select
                  value={selectedAccountId}
                  onChange={(e) => setSelectedAccountId(Number(e.target.value))}
                  className="rounded-xl border border-slate-300 bg-slate-50 px-3.5 py-1.5 text-xs font-bold text-slate-900 focus:border-[#1267CC] focus:outline-none"
                >
                  {platformAccounts.map((acc) => (
                    <option key={acc.id} value={acc.id}>
                      {acc.display_name} ({stateLabelVi(acc.status)})
                    </option>
                  ))}
                </select>
              )}

              {selectedAccountId > 0 &&
                (() => {
                  const acc = platformAccounts.find((a) => a.id === selectedAccountId);
                  if (!acc) return null;
                  return (
                    <div className="flex flex-wrap items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => void handleViewRemotePosts(acc)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                      >
                        <Eye className="w-3.5 h-3.5 text-[#1267CC]" /> Bài trên kênh
                      </button>
                      {acc.platform === "tiktok" && (
                        <button
                          type="button"
                          onClick={() => void handleViewTikTokCreatorInfo(acc)}
                          className="rounded-lg border border-purple-200 bg-purple-50 px-2.5 py-1 text-xs font-bold text-purple-800 hover:bg-purple-100"
                        >
                          Creator Info
                        </button>
                      )}
                      <button
                        type="button"
                        onClick={() => void handleRefreshAccount(acc.id)}
                        title="Làm mới Token & Quyền"
                        className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
                      >
                        <RefreshCw className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => void handleDisconnectAccount(acc)}
                        title="Ngắt kết nối kênh này"
                        className="rounded-lg border border-rose-200 bg-rose-50 p-1.5 text-rose-600 hover:bg-rose-100"
                      >
                        <Ban className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  );
                })()}
            </div>

            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => setShowTechDetails((s) => !s)}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                Trạng thái cấu hình
                {showTechDetails ? (
                  <ChevronUp className="w-3.5 h-3.5" />
                ) : (
                  <ChevronDown className="w-3.5 h-3.5" />
                )}
              </button>

              <button
                type="button"
                onClick={() => navigate("/social/config")}
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-3.5 py-2 text-xs font-bold text-white hover:from-[#0369A1] hover:to-[#0284C7]"
              >
                <KeyRound className="w-3.5 h-3.5" /> Cấu hình API & Token
              </button>
            </div>
          </div>

          {showTechDetails && currentCap && (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3.5 text-xs space-y-1.5 text-slate-600">
              <div className="flex flex-wrap gap-2">
                <Badge tone={currentCap.configured ? "green" : "amber"}>
                  App Config: {currentCap.configured ? "Đã cấu hình" : "Chưa cấu hình"}
                </Badge>
                <Badge tone={caps?.media.https_public ? "green" : "amber"}>
                  Media HTTPS: {caps?.media.https_public ? "Sẵn sàng" : "Local/Chưa HTTPS"}
                </Badge>
                <Badge tone="neutral">Chế độ xóa bài: {currentCap.delete_mode}</Badge>
              </div>
              {currentCap.warnings.map((w, idx) => (
                <p key={idx} className="text-amber-800">
                  • {w}
                </p>
              ))}
              {currentCap.notes.map((n, idx) => (
                <p key={idx} className="text-slate-500">
                  • {n}
                </p>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 3. Main 2-Column Workspace: Left = Native Platform Composer, Right = QR / Status + Platform History */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* LEFT 7 COLS: NATIVE PLATFORM COMPOSER */}
        <div className="lg:col-span-7 rounded-2xl border border-slate-200/90 bg-white p-6 shadow-xs space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3.5">
            <div>
              <h2 className="text-base font-extrabold text-slate-900">
                {selectedPost
                  ? `Chỉnh sửa bài ${meta.shortLabel} #${selectedPost.id}`
                  : `Soạn bài ${meta.shortLabel} mới`}
              </h2>
              {selectedPost && (
                <div className="mt-1 flex items-center gap-2">
                  <Badge tone={stateBadgeTone(currentTarget?.state || selectedPost.state)}>
                    {stateLabelVi(currentTarget?.state || selectedPost.state)}
                  </Badge>
                  {isPostLocked && (
                    <button
                      type="button"
                      onClick={handleDuplicateToNewDraft}
                      className="inline-flex items-center gap-1 text-xs font-bold text-[#1267CC] hover:underline"
                    >
                      <CopyPlus className="w-3.5 h-3.5" /> Nhân bản thành bài mới
                    </button>
                  )}
                </div>
              )}
            </div>

            {/* 1-Click AI Assistants */}
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setAiTopic(title || bodyText.slice(0, 120));
                  setAiCopyOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-violet-200 bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-800 hover:bg-violet-100"
              >
                <Sparkles className="w-3.5 h-3.5" /> AI Viết bài {meta.shortLabel}
              </button>
              <button
                type="button"
                onClick={() => setAiImageOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-sky-200 bg-sky-50 px-3 py-1.5 text-xs font-bold text-sky-800 hover:bg-sky-100"
              >
                <ImagePlus className="w-3.5 h-3.5" /> AI Tạo ảnh ({meta.defaultAspectRatio})
              </button>
            </div>
          </div>

          {/* PLATFORM-SPECIFIC FIELDS */}

          {/* A) ZALO OA FIELDS */}
          {currentPlatform === "zalo_oa" && (
            <div className="space-y-4">
              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                  <label className="text-xs font-bold text-slate-700">
                    Chế độ hiển thị khi đăng lên Zalo OA
                  </label>
                  <label className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-600 cursor-pointer">
                    <input
                      type="checkbox"
                      checked={zaloOaComment === "show"}
                      onChange={(e) => setZaloOaComment(e.target.checked ? "show" : "hide")}
                      className="rounded border-slate-300 text-[#0284C7] focus:ring-[#0284C7]"
                    />
                    Cho phép bình luận
                  </label>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <button
                    type="button"
                    onClick={() => setZaloOaStatus("show")}
                    className={`rounded-xl border p-3 text-left transition ${
                      zaloOaStatus === "show"
                        ? "border-emerald-500 bg-emerald-50/70 ring-2 ring-emerald-500/20"
                        : "border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <p className="text-xs font-extrabold text-slate-900">
                      🌐 Xuất bản luôn (Công khai)
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Hiển thị công khai ngay trên trang Zalo OA
                    </p>
                  </button>

                  <button
                    type="button"
                    onClick={() => setZaloOaStatus("hide")}
                    className={`rounded-xl border p-3 text-left transition ${
                      zaloOaStatus === "hide"
                        ? "border-amber-500 bg-amber-50/70 ring-2 ring-amber-500/20"
                        : "border-slate-200 hover:bg-slate-50"
                    }`}
                  >
                    <p className="text-xs font-extrabold text-slate-900">
                      👁️‍🗨️ Đăng ẩn trên Zalo OA
                    </p>
                    <p className="mt-0.5 text-[11px] text-slate-500">
                      Đẩy lên OA ở chế độ Ẩn (duyệt / bật hiện sau)
                    </p>
                  </button>
                </div>
              </div>

              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-xs font-bold text-slate-700">
                    Tiêu đề bài viết Zalo OA <span className="text-rose-600">*</span>
                  </label>
                  <span className="text-[11px] text-slate-400">{title.length}/150</span>
                </div>
                <input
                  type="text"
                  maxLength={150}
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  placeholder="Nhập tiêu đề bài viết hiển thị trên Zalo OA..."
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold text-slate-900 focus:border-[#1267CC] focus:outline-none"
                />
              </div>

              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                  <label className="text-xs font-bold text-slate-700">
                    Tóm tắt ngắn / Sapô{" "}
                    <span className="text-rose-600" title="Bắt buộc trước khi đăng hoặc hẹn giờ Zalo OA; có thể để trống khi Lưu nháp">
                      *
                    </span>
                    <span className="ml-1.5 font-normal text-[11px] text-slate-500">
                      (Mặc định trống • Có thể lưu nháp trống)
                    </span>
                  </label>
                  <div className="flex items-center gap-3">
                    <button
                      type="button"
                      onClick={() => {
                        const extracted = extractSummaryFromBody(bodyText, 300);
                        if (!extracted) {
                          toast.info("Vui lòng nhập nội dung bài viết trước khi tự trích tóm tắt.");
                          return;
                        }
                        setDescription(extracted);
                      }}
                      className="text-[11px] font-semibold text-[#1267CC] hover:underline"
                    >
                      Tự trích từ nội dung
                    </button>
                    <span className="text-[11px] text-slate-400">{description.length}/300</span>
                  </div>
                </div>
                <textarea
                  rows={2}
                  maxLength={300}
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="Mặc định để trống. Nhập tay hoặc nhấn 'Tự trích từ nội dung' trước khi đăng/hẹn giờ lên Zalo OA..."
                  className="w-full rounded-xl border border-slate-300 p-3 text-xs text-slate-800 focus:border-[#1267CC] focus:outline-none"
                />
              </div>
            </div>
          )}

          {/* B) ZALO PERSONAL OPTIONAL TITLE */}
          {currentPlatform === "zalo_personal" && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Tiêu đề bài viết
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="Nhập tiêu đề..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm font-semibold text-slate-900 focus:border-[#0284C7] focus:outline-none"
              />
            </div>
          )}

          {/* B2) FACEBOOK FANPAGE VISIBILITY MODE */}
          {currentPlatform === "facebook_page" && (
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                Chế độ hiển thị bài đăng trên Facebook Fanpage
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                <button
                  type="button"
                  onClick={() => setFbPublished(true)}
                  className={`rounded-xl border p-3 text-left transition ${
                    fbPublished
                      ? "border-emerald-500 bg-emerald-50/70 ring-2 ring-emerald-500/20"
                      : "border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <p className="text-xs font-extrabold text-slate-900">
                    🌐 Đăng công khai (Xuất bản ngay)
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Hiển thị công khai trên bảng tin Fanpage
                  </p>
                </button>

                <button
                  type="button"
                  onClick={() => setFbPublished(false)}
                  className={`rounded-xl border p-3 text-left transition ${
                    !fbPublished
                      ? "border-amber-500 bg-amber-50/70 ring-2 ring-amber-500/20"
                      : "border-slate-200 hover:bg-slate-50"
                  }`}
                >
                  <p className="text-xs font-extrabold text-slate-900">
                    🔒 Đăng ẩn / Riêng tư Admin
                  </p>
                  <p className="mt-0.5 text-[11px] text-slate-500">
                    Chỉ Admin Fanpage thấy (có thể bật Công khai sau)
                  </p>
                </button>
              </div>
            </div>
          )}

          {/* C) DEDICATED TIKTOK COMPOSER vs NON-TIKTOK COMPOSER */}
          {currentPlatform === "tiktok" ? (
            <TikTokDedicatedForm
              attachmentMode={attachmentMode}
              onAttachmentModeChange={setAttachmentMode}
              ttState={ttState}
              onTtStateChange={setTtState}
              photoTitle={title}
              onPhotoTitleChange={setTitle}
              textBody={bodyText}
              onTextBodyChange={setBodyText}
              mediaEditor={mediaEditor}
              videoEditor={videoEditor}
              onVideoPreviewSrcChange={setTtVideoPreviewSrc}
              selectedAccount={selectedPlatformAccount}
              capability={currentCap}
              creatorInfo={ttCreatorInfo}
              loadingCreatorInfo={loadingTtCreatorInfo}
              onRefreshCreatorInfo={() => {
                if (selectedAccountId > 0) {
                  void fetchActiveTikTokCreatorInfo(selectedAccountId);
                }
              }}
              working={working}
              onToastSuccess={toast.success}
              onToastError={toast.error}
            />
          ) : (
            <>
              {/* MAIN CONTENT / CAPTION FIELD (TAILORED LABEL PER PLATFORM) */}
              <div>
                <div className="flex items-center justify-between mb-1">
                  <label className="text-xs font-bold text-slate-700">
                    {currentPlatform === "zalo_oa"
                      ? "Nội dung chi tiết bài viết Zalo OA"
                      : currentPlatform === "facebook_page"
                      ? "Nội dung bài đăng Fanpage (Status & Hashtag)"
                      : "Nội dung chia sẻ lên Zalo Cá nhân"}{" "}
                    <span className="text-rose-600">*</span>
                  </label>
                  <span className="text-[11px] text-slate-400">
                    {bodyText.length}
                    {currentPlatform === "zalo_personal" ? "/5000" : ""} ký tự
                  </span>
                </div>
                <textarea
                  rows={8}
                  value={bodyText}
                  onChange={(e) => setBodyText(e.target.value)}
                  placeholder="Nhập nội dung bài viết, thông điệp chính, thông tin liên hệ và #hashtag..."
                  className="w-full rounded-xl border border-slate-300 p-3.5 text-sm leading-relaxed text-slate-800 focus:border-[#1267CC] focus:outline-none"
                />
              </div>

              {/* FACEBOOK LINK ATTACHMENT */}
              {currentPlatform === "facebook_page" && (
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Liên kết đính kèm bài đăng Fanpage (Tùy chọn — HTTP/HTTPS hoặc dán thẳng link trong ô Nội dung)
                  </label>
                  <input
                    type="url"
                    value={fbLink}
                    onChange={(e) => setFbLink(e.target.value)}
                    placeholder="https://titkul.vn/..."
                    className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs font-mono"
                  />
                </div>
              )}

              {/* SECTION 1: IMAGE ATTACHMENTS (F1 — Strictly separated from Video!) */}
              <SocialMediaEditor
                editor={mediaEditor}
                platform={currentPlatform}
                isZaloOa={currentPlatform === "zalo_oa"}
                isFacebookPage={currentPlatform === "facebook_page"}
                allowVideo={false}
                disabled={working || (attachmentMode === "video" && Boolean(videoEditor.video))}
                lockReason={
                  attachmentMode === "video" && videoEditor.video
                    ? "Bài viết đang ở chế độ Đăng Video bên dưới — bộ ảnh bài viết không gửi lẫn cùng video (bấm 'Chuyển về đăng Bộ ảnh' hoặc 'Xóa video' ở mục Video nếu muốn đăng bài ảnh)."
                    : undefined
                }
              />

              {/* SECTION 2: DEDICATED VIDEO SECTION (F2 — No Cloudflare R2, separated from Images!) */}
              <SocialVideoSection
                videoEditor={videoEditor}
                mode={attachmentMode}
                onModeChange={setAttachmentMode}
                onPreviewSrcChange={setTtVideoPreviewSrc}
                hasGalleryImages={mediaItems.length > 0}
                activeChannels={[currentPlatform]}
                disabled={working}
              />
            </>
          )}

          {/* ZALO PERSONAL QR EXPIRY PICKER */}
          {currentPlatform === "zalo_personal" && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-blue-100 bg-blue-50/40 px-4 py-2.5 text-xs">
              <span className="font-semibold text-slate-700">
                Thời hạn hiệu lực của Mã QR chia sẻ:
              </span>
              <select
                value={qrTtlHours}
                onChange={(e) => setQrTtlHours(Number(e.target.value))}
                className="rounded-lg border border-slate-300 bg-white px-3 py-1.5 font-bold text-slate-800"
              >
                <option value={24}>24 giờ (1 ngày)</option>
                <option value={48}>48 giờ (2 ngày)</option>
                <option value={72}>72 giờ (3 ngày)</option>
                <option value={168}>7 ngày</option>
              </select>
            </div>
          )}

          {/* ACTION FOOTER — CRYSTAL CLEAR 1-STEP BUTTONS */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <button
              type="button"
              disabled={working}
              onClick={() => void handleSaveDraftOnly()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              <Save className="w-4 h-4 text-slate-500" />
              Lưu nháp
            </button>

            {currentPlatform === "zalo_personal" ? (
              <button
                type="button"
                disabled={working}
                onClick={() => void handleOneClickZaloQr()}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-6 py-3 text-xs sm:text-sm font-extrabold text-white shadow-md hover:from-[#0369A1] hover:to-[#0284C7] disabled:opacity-50"
              >
                {working ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <QrCode className="w-4 h-4" />
                )}
                Lưu & Tạo Mã QR Zalo
              </button>
            ) : (
              <div className="flex flex-wrap items-center gap-2">
                {currentTarget?.state === "published" ? (
                  <button
                    type="button"
                    disabled={working}
                    onClick={() => void handleRemoteUpdatePublished()}
                    className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-5 py-2.5 text-xs sm:text-sm font-extrabold text-white shadow-sm hover:from-[#0369A1] hover:to-[#0284C7] disabled:opacity-50"
                  >
                    {working && <Loader2 className="w-4 h-4 animate-spin" />}
                    Cập nhật trên {meta.shortLabel}
                  </button>
                ) : (
                  <>
                    <button
                      type="button"
                      disabled={working || Boolean(tiktokDirectGateError)}
                      title={tiktokDirectGateError || undefined}
                      onClick={() => setScheduleOpen(true)}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-sky-200 bg-sky-50 px-4 py-2.5 text-xs font-bold text-[#0284C7] hover:bg-sky-100 disabled:opacity-50"
                    >
                      <CalendarClock className="w-4 h-4" />
                      Hẹn giờ
                    </button>

                    <button
                      type="button"
                      disabled={working || Boolean(tiktokDirectGateError)}
                      title={tiktokDirectGateError || undefined}
                      onClick={() => void handleOneClickPublishOAuth()}
                      className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-5 py-2.5 text-xs sm:text-sm font-extrabold text-white shadow-md hover:from-[#0369A1] hover:to-[#0284C7] disabled:opacity-50"
                    >
                      {working ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <Send className="w-4 h-4" />
                      )}
                      {currentPlatform === "tiktok" && ttState.postMode === "MEDIA_UPLOAD"
                        ? "Gửi vào TikTok Inbox"
                        : currentPlatform === "zalo_oa"
                          ? zaloOaStatus === "hide"
                            ? "Đăng ẩn lên Zalo OA"
                            : "Xuất bản luôn lên Zalo OA"
                          : currentPlatform === "facebook_page"
                            ? fbPublished
                              ? "Đăng công khai lên Fanpage"
                              : "Đăng ẩn lên Fanpage"
                            : `Đăng ngay lên ${meta.shortLabel}`}
                    </button>
                  </>
                )}
              </div>
            )}
          </div>
        </div>

        {/* RIGHT 5 COLS: LIVE PLATFORM PREVIEW / QR / CHANNEL RESULT + COLLAPSIBLE CHANNEL POSTS LIST */}
        <div className="lg:col-span-5 space-y-5">
          {/* 0A) ZALO OA AUTHENTIC ARTICLE & BROADCAST PREVIEW */}
          {currentPlatform === "zalo_oa" && (
            <ZaloOaPreviewCard
              attachmentMode={attachmentMode}
              title={title}
              description={description}
              bodyText={bodyText}
              status={zaloOaStatus}
              comment={zaloOaComment}
              images={mediaItems.filter((m) => m.media_kind === "image")}
              video={videoEditor.video}
              videoPreviewSrc={ttVideoPreviewSrc}
              selectedAccount={selectedPlatformAccount}
              importingLinkCover={importingLinkCover}
              onImportLinkPreview={(lp, opts) => {
                void importLinkCoverImageToZaloOa(lp, opts);
              }}
            />
          )}

          {/* 0B) FACEBOOK FANPAGE AUTHENTIC MULTI-PHOTO GRID & FEED PREVIEW */}
          {currentPlatform === "facebook_page" && (
            <FacebookPagePreviewCard
              attachmentMode={attachmentMode}
              message={bodyText}
              link={fbLink}
              published={fbPublished}
              images={mediaItems.filter((m) => m.media_kind === "image")}
              video={videoEditor.video}
              videoPreviewSrc={ttVideoPreviewSrc}
              selectedAccount={selectedPlatformAccount}
            />
          )}

          {/* 0C) TIKTOK NATIVE 9:16 VERTICAL PHONE PREVIEW */}
          {currentPlatform === "tiktok" && (
            <TikTokPhonePreviewCard
              attachmentMode={attachmentMode}
              ttState={ttState}
              photoTitle={title}
              textBody={bodyText}
              images={mediaItems.filter((m) => m.media_kind === "image")}
              video={videoEditor.video}
              videoPreviewSrc={ttVideoPreviewSrc}
              creatorInfo={ttCreatorInfo}
              selectedAccount={selectedPlatformAccount}
            />
          )}

          {/* 1) ZALO PERSONAL INSTANT QR RESULT CARD */}
          {currentPlatform === "zalo_personal" && (activeQr || currentTarget) && (
            <div className="rounded-2xl border-2 border-[#1267CC]/30 bg-white p-5 shadow-sm space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
                  <QrCode className="w-4 h-4 text-[#1267CC]" />
                  Mã QR Quét Đăng Zalo Cá nhân
                </h3>
                {currentTarget && (
                  <Badge tone={stateBadgeTone(currentTarget.state)}>
                    {stateLabelVi(currentTarget.state)}
                  </Badge>
                )}
              </div>

              {activeQr ? (
                <div className="flex flex-col items-center text-center space-y-3 rounded-xl bg-blue-50/50 border border-blue-200 p-4">
                  <img
                    src={toSameOriginSharePath(activeQr.qr_png_url)}
                    alt="Mã QR Chia sẻ Zalo"
                    referrerPolicy="no-referrer"
                    className="h-48 w-48 rounded-2xl border border-slate-200 bg-white p-2.5 shadow-sm"
                  />
                  <div className="text-xs text-slate-600 space-y-1">
                    <p className="font-bold text-slate-900">
                      Mở Camera hoặc Zalo trên điện thoại để quét mã này
                    </p>
                    <p>
                      Hết hạn lúc:{" "}
                      <strong>
                        {new Date(activeQr.expires_at).toLocaleString("vi-VN")}
                      </strong>
                    </p>
                  </div>

                  <div className="w-full flex items-center gap-1.5">
                    <input
                      type="text"
                      readOnly
                      value={activeQr.share_url}
                      className="flex-1 rounded-lg border border-slate-300 bg-white px-2.5 py-1.5 text-[11px] font-mono text-slate-700"
                    />
                    <button
                      type="button"
                      onClick={() => {
                        void navigator.clipboard.writeText(activeQr.share_url);
                        toast.success("Đã copy liên kết mở trên điện thoại");
                      }}
                      className="inline-flex items-center gap-1 rounded-lg bg-[#1267CC] px-3 py-1.5 text-xs font-bold text-white"
                    >
                      <Copy className="w-3.5 h-3.5" /> Copy
                    </button>
                  </div>

                  <div className="flex flex-wrap items-center justify-center gap-3 pt-1 text-xs">
                    <a
                      href={activeQr.share_url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-bold text-[#1267CC] hover:underline"
                    >
                      Mở thử trang di động <ExternalLink className="w-3.5 h-3.5" />
                    </a>
                    <a
                      href={activeQr.qr_download_url}
                      download={`qr-zalo-post-${activeQr.post_id}.png`}
                      className="font-semibold text-slate-700 hover:underline"
                    >
                      Tải ảnh QR
                    </a>
                    <button
                      type="button"
                      onClick={() => void handleRevokeQr(activeQr.package_id)}
                      className="font-semibold text-rose-600 hover:underline"
                    >
                      Thu hồi mã
                    </button>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-center space-y-2">
                  <p className="text-xs text-slate-600">
                    Nhấn <strong>&ldquo;Tạo Mã QR Đăng Zalo Ngay&rdquo;</strong> để cấp mã QR mới cho bài viết này.
                  </p>
                </div>
              )}

              {currentTarget && (
                <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-slate-100 text-xs">
                  {currentTarget.manually_shared_at ? (
                    <span className="text-emerald-700 font-bold">
                      ✓ Đã xác nhận đăng bởi {currentTarget.manually_shared_by} (
                      {new Date(currentTarget.manually_shared_at).toLocaleString("vi-VN")})
                    </span>
                  ) : (
                    <span className="text-slate-500">
                      Sau khi đăng xong trên điện thoại:
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => setManualShareOpen(true)}
                    className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-emerald-50 px-3 py-1.5 font-bold text-emerald-800 hover:bg-emerald-100"
                  >
                    <UserCheck className="w-3.5 h-3.5" /> Đánh dấu Đã đăng Zalo
                  </button>
                </div>
              )}

              {qrHistory.length > 0 && (
                <div className="border-t border-slate-100 pt-2.5 space-y-1">
                  <p className="text-[11px] font-bold uppercase text-slate-400">
                    Lịch sử quét mã QR của bài này
                  </p>
                  {qrHistory.slice(0, 3).map((h) => (
                    <div
                      key={h.id}
                      className="flex items-center justify-between text-xs text-slate-600"
                    >
                      <span>
                        Mã #{h.id} • Đã quét mở: <strong>{h.open_count} lần</strong>
                      </span>
                      {h.is_active ? (
                        <button
                          type="button"
                          onClick={() => void handleRevokeQr(h.id)}
                          className="text-rose-600 font-semibold hover:underline"
                        >
                          Thu hồi
                        </button>
                      ) : (
                        <span className="text-slate-400">Hết hiệu lực</span>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* 2) OAUTH TARGET LIVE STATUS CARD (Zalo OA / Facebook Fanpage / TikTok) */}
          {currentPlatform !== "zalo_personal" && currentTarget && (
            <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <p className="text-xs font-bold text-slate-500">Trạng thái trên kênh</p>
                  <p className="text-sm font-extrabold text-slate-900">
                    {currentTarget.account_display_name || meta.shortLabel}
                  </p>
                </div>
                <div className="flex items-center gap-1.5">
                  {currentPlatform === "zalo_oa" && currentTarget.state === "published" && (
                    <Badge
                      tone={
                        String(currentTarget.platform_payload?.status || "show") === "hide"
                          ? "amber"
                          : "green"
                      }
                    >
                      {String(currentTarget.platform_payload?.status || "show") === "hide"
                        ? "Đang ẩn trên OA"
                        : "Công khai trên OA"}
                    </Badge>
                  )}
                  {currentPlatform === "facebook_page" && currentTarget.state === "published" && (
                    <Badge
                      tone={
                        currentTarget.platform_payload?.published === false
                          ? "amber"
                          : "green"
                      }
                    >
                      {currentTarget.platform_payload?.published === false
                        ? "Đang ẩn (Chỉ Admin)"
                        : "Công khai trên Fanpage"}
                    </Badge>
                  )}
                  <Badge tone={stateBadgeTone(currentTarget.state)}>
                    {stateLabelVi(currentTarget.state)}
                  </Badge>
                </div>
              </div>

              {currentTarget.last_error_message && (
                <div className="rounded-xl border border-rose-200 bg-rose-50 p-3 text-xs text-rose-900 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold">{currentTarget.last_error_code}</p>
                    <p>{currentTarget.last_error_message}</p>
                  </div>
                </div>
              )}

              {currentTarget.external_url && (
                <a
                  href={currentTarget.external_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex items-center gap-1.5 text-xs font-bold text-[#1267CC] hover:underline"
                >
                  Mở bài đã đăng trên {meta.shortLabel}{" "}
                  <ExternalLink className="w-3.5 h-3.5" />
                </a>
              )}

              <div className="flex flex-wrap items-center gap-2 pt-2 border-t border-slate-100">
                {["publishing", "queued_in_inbox", "published"].includes(
                  currentTarget.state
                ) && (
                  <button
                    type="button"
                    onClick={() => void handleSyncStatus(currentTarget.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <RefreshCw className="w-3.5 h-3.5" /> Đồng bộ trạng thái
                  </button>
                )}
                {currentTarget.state === "failed" && (
                  <button
                    type="button"
                    onClick={() => void handleRetryTarget(currentTarget.id)}
                    className="inline-flex items-center gap-1 rounded-lg bg-amber-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-amber-700"
                  >
                    <RotateCcw className="w-3.5 h-3.5" /> Thử đăng lại
                  </button>
                )}
                {currentTarget.state === "published" && (
                  <button
                    type="button"
                    onClick={() => void handleRemoteDeleteTarget(currentTarget.id)}
                    className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-3 py-1.5 text-xs font-bold text-rose-700 hover:bg-rose-100"
                  >
                    <Trash2 className="w-3.5 h-3.5" /> Gỡ bài trên kênh
                  </button>
                )}
              </div>
            </div>
          )}

          {/* 3) COLLAPSIBLE LIST OF POSTS FOR THIS SPECIFIC PLATFORM */}
          <div className="rounded-2xl border border-slate-200/90 bg-white shadow-xs overflow-hidden">
            <div
              onClick={toggleHistoryExpanded}
              className={`flex items-center justify-between px-5 py-3.5 cursor-pointer select-none hover:bg-slate-50/70 transition ${
                historyExpanded ? "border-b border-slate-100" : ""
              }`}
            >
              <div>
                <h3 className="text-sm font-extrabold text-slate-900 flex items-center gap-2">
                  <span>
                    Bài đăng {meta.shortLabel} ({posts.length})
                  </span>
                  <span className="text-[11px] font-semibold text-slate-400">
                    {historyExpanded ? "• Đang mở" : "• Đã thu gọn"}
                  </span>
                </h3>
                {historyExpanded && (
                  <label
                    onClick={(e) => e.stopPropagation()}
                    className="mt-0.5 inline-flex items-center gap-1.5 text-[11px] text-slate-500 cursor-pointer"
                  >
                    <input
                      type="checkbox"
                      checked={showAllDrafts}
                      onChange={(e) => setShowAllDrafts(e.target.checked)}
                      className="rounded border-slate-300"
                    />
                    Hiện cả bài nháp từ kênh khác để dùng lại
                  </label>
                )}
              </div>
              <div className="flex items-center gap-1.5">
                <button
                  type="button"
                  title="Làm mới danh sách bài đăng"
                  onClick={(e) => {
                    e.stopPropagation();
                    void loadPosts(selectedPost?.id);
                  }}
                  className="rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:bg-slate-100"
                >
                  <RefreshCw className="w-3.5 h-3.5" />
                </button>
                <button
                  type="button"
                  aria-expanded={historyExpanded}
                  aria-label={
                    historyExpanded
                      ? `Thu gọn danh sách bài đăng ${meta.shortLabel}`
                      : `Mở rộng danh sách bài đăng ${meta.shortLabel}`
                  }
                  title={
                    historyExpanded
                      ? "Kéo lên để thu gọn danh sách bài đăng"
                      : "Kéo xuống để xem lại lịch sử bài đăng"
                  }
                  onClick={(e) => {
                    e.stopPropagation();
                    toggleHistoryExpanded();
                  }}
                  className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100"
                >
                  {historyExpanded ? (
                    <>
                      <span className="hidden sm:inline">Thu gọn</span>
                      <ChevronUp className="w-4 h-4 text-[#1267CC]" />
                    </>
                  ) : (
                    <>
                      <span className="hidden sm:inline">Xem lại</span>
                      <ChevronDown className="w-4 h-4 text-[#1267CC]" />
                    </>
                  )}
                </button>
              </div>
            </div>

            {historyExpanded && (() => {
              const isPostRemoteDeleted = (p: SocialPost): boolean => {
                const pt = p.targets.find((t) => t.platform === currentPlatform);
                return Boolean(
                  pt &&
                    (pt.last_error_code === "remote_post_deleted" ||
                      Boolean(pt.remote_deleted_at) ||
                      pt.last_sync_summary?.outcome === "remote_deleted")
                );
              };
              const remoteDeletedPostsCount = posts.filter(isPostRemoteDeleted).length;
              const filteredHistoryPosts =
                historyFilter === "remote_deleted"
                  ? posts.filter(isPostRemoteDeleted)
                  : posts;

              return (
                <>
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 bg-slate-50/70 px-4 py-2">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => setHistoryFilter("all")}
                        className={`rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                          historyFilter === "all"
                            ? "bg-[#1267CC] text-white shadow-2xs"
                            : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-100"
                        }`}
                      >
                        Tất cả ({posts.length})
                      </button>
                      <button
                        type="button"
                        onClick={() =>
                          setHistoryFilter((prev) =>
                            prev === "remote_deleted" ? "all" : "remote_deleted"
                          )
                        }
                        className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-bold transition ${
                          historyFilter === "remote_deleted"
                            ? "bg-rose-600 text-white shadow-2xs"
                            : remoteDeletedPostsCount > 0
                            ? "bg-rose-50 text-rose-800 border border-rose-300 hover:bg-rose-100"
                            : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-100"
                        }`}
                      >
                        <AlertTriangle className="w-3 h-3" />
                        Không còn trên MXH ({remoteDeletedPostsCount})
                      </button>
                    </div>
                  </div>

                  <div className="divide-y divide-slate-100 max-h-[540px] overflow-y-auto">
                  {loadingPosts ? (
                    <div className="py-12 flex justify-center">
                      <Loader2 className="w-6 h-6 animate-spin text-[#1267CC]" />
                    </div>
                  ) : filteredHistoryPosts.length === 0 ? (
                    <div className="p-8 text-center text-xs text-slate-400">
                      {historyFilter === "remote_deleted" ? (
                        <>
                          Không có bài đăng nào trong mục <strong>Không còn trên MXH</strong>.
                        </>
                      ) : (
                        <>
                          Chưa có bài đăng nào trong mục <strong>{meta.shortLabel}</strong>.
                          <br />
                          Hãy soạn bài mới ở khung bên trái!
                        </>
                      )}
                    </div>
                  ) : (
                    filteredHistoryPosts.map((p) => {
                      const pTarget = p.targets.find((t) => t.platform === currentPlatform);
                      const displayState = pTarget ? pTarget.state : p.state;
                      const remoteGone = isPostRemoteDeleted(p);
                      const isSelected = selectedPost?.id === p.id;
                      return (
                        <div
                          key={p.id}
                          onClick={() => populateComposerFromPost(p)}
                          className={`cursor-pointer p-4 transition hover:bg-slate-50 ${
                            isSelected ? "bg-blue-50/60 border-l-4 border-l-[#1267CC]" : ""
                          }`}
                        >
                          <div className="flex items-center justify-between gap-2">
                            <span className="text-[11px] font-mono text-slate-400">
                              #{p.id}
                              {pTarget?.account_display_name
                                ? ` • ${pTarget.account_display_name}`
                                : ""}
                            </span>
                            <div className="flex items-center gap-1.5">
                              {remoteGone ? (
                                <Badge tone="red">Không còn trên MXH</Badge>
                              ) : (
                                <Badge tone={stateBadgeTone(displayState)}>
                                  {stateLabelVi(displayState)}
                                </Badge>
                              )}
                              <button
                                type="button"
                                title={remoteGone ? "Xóa khỏi Sota" : "Xóa bài"}
                                onClick={(e) => {
                                  e.stopPropagation();
                                  void handleDeletePost(p.id);
                                }}
                                className={`rounded px-1.5 py-1 inline-flex items-center gap-1 text-[11px] font-bold ${
                                  remoteGone
                                    ? "bg-rose-600 text-white hover:bg-rose-700"
                                    : "text-slate-400 hover:bg-rose-50 hover:text-rose-600"
                                }`}
                              >
                                <Trash2 className="w-3.5 h-3.5" />
                                {remoteGone && <span>Xóa</span>}
                              </button>
                            </div>
                          </div>
                          <p className="mt-1 text-xs font-bold text-slate-900 line-clamp-1">
                            {p.title || p.body_text.slice(0, 80)}
                          </p>
                          <p className="mt-0.5 text-xs text-slate-500 line-clamp-2">
                            {p.body_text}
                          </p>
                          {p.scheduled_at && p.state === "scheduled" && (
                            <p className="mt-1 text-[11px] font-semibold text-[#1267CC]">
                              ⏰ Hẹn đăng:{" "}
                              {new Date(p.scheduled_at).toLocaleString("vi-VN")}
                            </p>
                          )}
                        </div>
                      );
                    })
                  )}
                  </div>
                </>
              );
            })()}
          </div>
        </div>
      </div>

      {/* =====================================================================
       * MODALS (TAILORED TO CURRENT PLATFORM)
       * =================================================================== */}

      {/* 1. AI Copywriter for THIS Platform */}
      <Modal
        open={aiCopyOpen}
        onClose={() => setAiCopyOpen(false)}
        title={`AI Viết bài chuẩn ${meta.shortLabel}`}
        subtitle="AI sẽ tự động điền bản nháp vào khung soạn thảo để bạn chỉnh sửa và duyệt trước khi đăng"
      >
        <form onSubmit={handleGeneratePlatformAiCopy} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Bạn muốn viết về chủ đề / nội dung gì?
            </label>
            <textarea
              rows={3}
              required
              value={aiTopic}
              onChange={(e) => setAiTopic(e.target.value)}
              placeholder="VD: Thông báo lịch nghỉ Tết Dương lịch 2027 từ 01/01 đến 03/01/2027 của Công ty Cổ phần TITKUL..."
              className="w-full rounded-xl border border-slate-300 p-3 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Giọng văn mong muốn
            </label>
            <input
              type="text"
              value={aiTone}
              onChange={(e) => setAiTone(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setAiCopyOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Đóng
            </button>
            <button
              type="submit"
              disabled={generatingCopy}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {generatingCopy ? (
                <Loader2 className="w-3.5 h-3.5 animate-spin" />
              ) : (
                <Sparkles className="w-3.5 h-3.5" />
              )}
              Soạn nội dung {meta.shortLabel}
            </button>
          </div>
        </form>
      </Modal>

      {/* 2. AI Image Generator for THIS Platform */}
      <Modal
        open={aiImageOpen}
        onClose={() => setAiImageOpen(false)}
        title={`AI Tạo ảnh minh họa cho ${meta.shortLabel}`}
        subtitle="Sinh tệp hình ảnh thực tế và tự động đính kèm vào bài đang soạn"
      >
        <form onSubmit={handleGeneratePlatformAiImage} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Mô tả bức ảnh cần vẽ
            </label>
            <textarea
              rows={3}
              required
              value={aiImagePrompt}
              onChange={(e) => setAiImagePrompt(e.target.value)}
              placeholder="VD: Thiết kế thiệp thông báo nghỉ lễ Năm mới 2027 sang trọng, màu xanh navy chủ đạo..."
              className="w-full rounded-xl border border-slate-300 p-3 text-xs"
            />
          </div>
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Tỷ lệ khung hình
            </label>
            <select
              value={aiAspectRatio}
              onChange={(e) => setAiAspectRatio(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-bold"
            >
              <option value="16:9">16:9 (Ngang — Chuẩn Ảnh bìa Zalo OA)</option>
              <option value="1:1">1:1 (Vuông — Chuẩn Zalo cá nhân & Facebook Fanpage)</option>
              <option value="9:16">9:16 (Dọc — Chuẩn TikTok)</option>
              <option value="4:3">4:3</option>
              <option value="3:4">3:4</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setAiImageOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={generatingImage}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 text-xs font-bold text-white hover:bg-blue-700 disabled:opacity-50"
            >
              {generatingImage && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Tạo ảnh & Đính kèm
            </button>
          </div>
        </form>
      </Modal>

      {/* 3. Schedule Modal */}
      <Modal
        open={scheduleOpen}
        onClose={() => setScheduleOpen(false)}
        title={`Hẹn giờ đăng lên ${meta.shortLabel}`}
        subtitle="Worker chạy nền sẽ tự động đăng bài đúng giờ bạn chọn"
      >
        <form onSubmit={handleConfirmSchedule} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Thời gian đăng bài
            </label>
            <input
              type="datetime-local"
              required
              value={scheduleDt}
              onChange={(e) => setScheduleDt(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setScheduleOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold text-slate-700"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={working}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 text-xs font-bold text-white"
            >
              {working && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Xác nhận hẹn giờ
            </button>
          </div>
        </form>
      </Modal>

      {/* 4. Manual Share Confirm Modal (Zalo Personal) */}
      <Modal
        open={manualShareOpen}
        onClose={() => setManualShareOpen(false)}
        title="Xác nhận Đã đăng lên Zalo Cá nhân"
      >
        <form onSubmit={handleMarkManuallyShared} className="space-y-4">
          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Người đăng (Để trống sẽ lấy tên quản trị viên hiện tại)
            </label>
            <input
              type="text"
              value={manualSharerName}
              onChange={(e) => setManualSharerName(e.target.value)}
              placeholder="VD: Trần Trung Dũng"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs"
            />
          </div>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setManualShareOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold"
            >
              Hủy
            </button>
            <button
              type="submit"
              className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-5 py-2 text-xs font-bold text-white hover:bg-emerald-700"
            >
              <CheckCircle2 className="w-3.5 h-3.5" /> Xác nhận Hoàn tất
            </button>
          </div>
        </form>
      </Modal>

      {/* 5. Remote Posts Modal */}
      <Modal
        open={Boolean(remotePostsModal)}
        onClose={() => setRemotePostsModal(null)}
        title={
          remotePostsModal
            ? `Bài đã đăng trên kênh: ${remotePostsModal.account.display_name}`
            : ""
        }
        maxWidth="max-w-2xl"
      >
        {remotePostsModal && (
          <div className="space-y-2.5">
            {remotePostsModal.items.length === 0 ? (
              <p className="py-8 text-center text-xs text-slate-400">
                Chưa có bài đăng nào được trả về từ API kênh này.
              </p>
            ) : (
              remotePostsModal.items.map((it, idx) => (
                <div
                  key={String(it.id || idx)}
                  className="rounded-xl border border-slate-200 p-3 text-xs space-y-1"
                >
                  <p className="font-bold text-slate-900">
                    {String(it.title || it.message || it.video_description || `#${it.id || idx}`)}
                  </p>
                  {Boolean(it.permalink_url || it.share_url) && (
                    <a
                      href={String(it.permalink_url || it.share_url)}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 font-bold text-[#1267CC] hover:underline"
                    >
                      Xem bài gốc <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              ))
            )}
          </div>
        )}
      </Modal>

      {/* 6. TikTok Creator Info Modal */}
      <Modal
        open={Boolean(creatorInfoModal)}
        onClose={() => setCreatorInfoModal(null)}
        title={
          creatorInfoModal
            ? `TikTok Creator Info: ${creatorInfoModal.account.display_name}`
            : ""
        }
      >
        {creatorInfoModal && (
          <pre className="rounded-xl bg-slate-900 text-slate-100 p-4 text-xs font-mono overflow-x-auto">
            {JSON.stringify(creatorInfoModal.info, null, 2)}
          </pre>
        )}
      </Modal>
    </div>
  );
}

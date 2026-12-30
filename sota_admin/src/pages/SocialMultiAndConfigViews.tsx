import React, { useCallback, useEffect, useRef, useState } from "react";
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
  splitMediaToImagesAndVideo,
  useSocialVideo,
} from "../components/SocialVideoSection";
import { useNavigate } from "react-router-dom";
import { ApiError, apiFetch } from "../lib/api";
import {
  cancelQueuedJobsForPost,
  computeSocialPostFingerprint,
  extractSummaryFromBody,
  invalidateSocialDraftCachesForPost,
  ZALO_OA_SUMMARY_REQUIRED_MSG,
} from "../lib/socialSummary";
import type {
  SocialAccount,
  SocialCapability,
  SocialMediaRef,
  SocialPost,
  SocialTarget,
} from "../lib/types";
import { useApp } from "../context/AppContext";
import { AuthenticatedImage, Badge, Modal, Switch } from "../components/UiKit";
import { CloudflareLogo, PlatformBrandLogo } from "../components/SocialBrandIcons";
import {
  Check,
  Sparkles,
  ImagePlus,
  Send,
  CalendarClock,
  Save,
  Upload,
  Trash2,
  Copy,
  ExternalLink,
  KeyRound,
  ShieldCheck,
  Plus,
  RefreshCw,
  Ban,
  Loader2,
  Settings2,
  AlertTriangle,
} from "lucide-react";

type ChannelKey = "zalo_oa" | "zalo_personal" | "facebook_page" | "tiktok";

const CHANNEL_META: Array<{
  key: ChannelKey;
  label: string;
  tag: string;
  desc: string;
  activeCardClass: string;
  activeCheckClass: string;
}> = [
  {
    key: "zalo_oa",
    label: "Zalo OA",
    tag: "Official Account",
    desc: "Đăng bài viết chính thức lên kênh Zalo OA doanh nghiệp",
    activeCardClass:
      "border-[#0068FF] bg-gradient-to-br from-[#0068FF]/[0.07] via-sky-50/50 to-white ring-2 ring-[#0068FF]/20 shadow-sm",
    activeCheckClass: "bg-[#0068FF] border-[#0068FF] text-white shadow-xs",
  },
  {
    key: "zalo_personal",
    label: "Zalo cá nhân",
    tag: "Quét QR Di động",
    desc: "Tự động tạo Mã QR để điện thoại quét & đăng nhật ký Zalo",
    activeCardClass:
      "border-[#0088FF] bg-gradient-to-br from-sky-500/[0.08] via-emerald-50/40 to-white ring-2 ring-sky-500/20 shadow-sm",
    activeCheckClass: "bg-[#0080FF] border-[#0080FF] text-white shadow-xs",
  },
  {
    key: "facebook_page",
    label: "Facebook Fanpage",
    tag: "Meta Graph API",
    desc: "Đăng Status, liên kết hoặc Album nhiều ảnh lên Fanpage",
    activeCardClass:
      "border-[#1877F2] bg-gradient-to-br from-[#1877F2]/[0.08] via-indigo-50/40 to-white ring-2 ring-[#1877F2]/20 shadow-sm",
    activeCheckClass: "bg-[#1877F2] border-[#1877F2] text-white shadow-xs",
  },
  {
    key: "tiktok",
    label: "TikTok",
    tag: "Video & Photo",
    desc: "Gửi bản nháp vào TikTok Inbox hoặc đăng trực tiếp lên kênh",
    activeCardClass:
      "border-slate-900 bg-gradient-to-br from-slate-900/[0.06] via-rose-50/35 to-white ring-2 ring-[#FE2C55]/25 shadow-sm",
    activeCheckClass: "bg-slate-900 border-slate-900 text-white shadow-xs",
  },
];

interface SharePackageCreated {
  package_id: number;
  target_id: number;
  post_id: number;
  share_url: string;
  qr_png_url: string;
  qr_download_url: string;
  expires_at: string;
  media_count: number;
}

interface ChannelDispatchResult {
  platform: ChannelKey;
  label: string;
  ok: boolean;
  summary: string;
  qr?: SharePackageCreated;
}

interface SocialHealthAlert {
  severity: "critical" | "warning";
  code: string;
  message: string;
}

interface WorkerHeartbeatInfo {
  status: "online" | "stale" | "offline";
  service?: string;
  queue?: string;
  worker_id: string | null;
  pid: number | null;
  age_seconds: number | null;
  last_heartbeat_at: string | null;
}

interface SocialHealthResponse {
  status: "healthy" | "degraded" | "critical";
  mode?: "single" | "dual";
  checked_at?: string | null;
  db: {
    connected: boolean;
    latency_ms: number;
  };
  worker: WorkerHeartbeatInfo;
  workers?: {
    general?: WorkerHeartbeatInfo;
    tiktok?: WorkerHeartbeatInfo;
    all?: WorkerHeartbeatInfo;
  };
  affected_queues?: string[];
  queue: {
    queued_total: number;
    queued_overdue: number;
    running_active: number;
    running_lease_expired: number;
    failed_24h: number;
    dead_letter_total: number;
  };
  alerts: SocialHealthAlert[];
}

function useSocialHealthCheck() {
  const [health, setHealth] = useState<SocialHealthResponse | null>(null);
  const [checkingHealth, setCheckingHealth] = useState(false);

  const refreshHealth = useCallback(async (manual = false) => {
    if (manual) setCheckingHealth(true);
    try {
      const res = await apiFetch<SocialHealthResponse>("/api/admin/social/health");
      setHealth(res);
    } catch {
      // Best-effort health check — never block or break composer/config views
    } finally {
      if (manual) setCheckingHealth(false);
    }
  }, []);

  useEffect(() => {
    void refreshHealth(false);
  }, [refreshHealth]);

  return { health, checkingHealth, refreshHealth };
}

function SocialHealthAlertBanner({
  health,
  checking,
  onRefresh,
}: {
  health: SocialHealthResponse | null;
  checking: boolean;
  onRefresh: () => void;
}) {
  if (!health || !Array.isArray(health.alerts) || health.alerts.length === 0) {
    return null;
  }

  const isCritical =
    health.status === "critical" ||
    health.alerts.some((a) => a?.severity === "critical");

  const workerStatus = health.worker?.status ?? "offline";
  const queuedTotal = health.queue?.queued_total ?? 0;
  const deadLetterTotal = health.queue?.dead_letter_total ?? 0;

  const containerCls = isCritical
    ? "border-rose-300 bg-rose-50/95 text-rose-950"
    : "border-amber-300 bg-amber-50/95 text-amber-950";
  const iconCls = isCritical ? "text-rose-600" : "text-amber-600";
  const buttonCls = isCritical
    ? "border-rose-300 bg-white text-rose-800 hover:bg-rose-100"
    : "border-amber-300 bg-white text-amber-900 hover:bg-amber-100";

  return (
    <div
      role="alert"
      className={`rounded-2xl border px-4 py-3.5 shadow-2xs transition ${containerCls}`}
    >
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="flex items-start gap-3 min-w-0 flex-1">
          <AlertTriangle className={`w-5 h-5 shrink-0 mt-0.5 ${iconCls}`} />
          <div className="space-y-1.5 min-w-0 flex-1 text-xs">
            <div className="flex flex-wrap items-center gap-2">
              <p className="font-extrabold text-sm">
                {isCritical
                  ? "Cảnh báo hàng đợi xuất bản mạng xã hội"
                  : "Lưu ý trạng thái tiến trình đăng bài"}
              </p>
              {health.mode === "dual" && health.workers?.general && health.workers?.tiktok ? (
                <>
                  <Badge
                    tone={
                      health.workers.general.status === "online"
                        ? "green"
                        : health.workers.general.status === "stale"
                        ? "amber"
                        : "red"
                    }
                  >
                    FB/Zalo Worker:{" "}
                    {health.workers.general.status === "online"
                      ? "Đang chạy"
                      : health.workers.general.status === "stale"
                      ? "Phản hồi chậm"
                      : "Đang dừng"}
                  </Badge>
                  <Badge
                    tone={
                      health.workers.tiktok.status === "online"
                        ? "green"
                        : health.workers.tiktok.status === "stale"
                        ? "amber"
                        : "red"
                    }
                  >
                    TikTok Worker:{" "}
                    {health.workers.tiktok.status === "online"
                      ? "Đang chạy"
                      : health.workers.tiktok.status === "stale"
                      ? "Phản hồi chậm"
                      : "Đang dừng"}
                  </Badge>
                </>
              ) : (
                <Badge tone={isCritical ? "red" : "amber"}>
                  Worker:{" "}
                  {workerStatus === "online"
                    ? "Đang chạy"
                    : workerStatus === "stale"
                    ? "Phản hồi chậm"
                    : "Đang dừng"}
                </Badge>
              )}
              {queuedTotal > 0 && (
                <Badge tone="blue">Đang chờ: {queuedTotal}</Badge>
              )}
              {deadLetterTotal > 0 && (
                <Badge tone="red">Dead-letter: {deadLetterTotal}</Badge>
              )}
            </div>
            <ul className="space-y-1 leading-relaxed">
              {health.alerts.map((alertItem, idx) => (
                <li key={`${alertItem?.code ?? "alert"}-${idx}`} className="flex items-start gap-1.5">
                  <span className="font-bold">•</span>
                  <span>{alertItem?.message ?? ""}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>

        <button
          type="button"
          disabled={checking}
          onClick={onRefresh}
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold shadow-2xs transition disabled:opacity-60 ${buttonCls}`}
        >
          <RefreshCw className={`w-3.5 h-3.5 ${checking ? "animate-spin" : ""}`} />
          Kiểm tra lại
        </button>
      </div>
    </div>
  );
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

/* ============================================================================
 * 1. MULTI-CHANNEL UNIFIED COMPOSER ("Đăng bài chung — Click ô nào đăng kênh đó")
 * ========================================================================== */
export function SocialMultiPostView({
  accounts,
}: {
  accounts: SocialAccount[];
  onRefreshAccounts: () => Promise<void>;
}) {
  const navigate = useNavigate();
  const { toast, confirmAction } = useApp();
  const { health, checkingHealth, refreshHealth } = useSocialHealthCheck();

  // Checkbox selection for the 4 platforms
  const [checked, setChecked] = useState<Record<ChannelKey, boolean>>({
    zalo_oa: true,
    zalo_personal: true,
    facebook_page: true,
    tiktok: false,
  });

  // Selected account per OAuth platform
  const [accountChoice, setAccountChoice] = useState<Record<string, number>>({});
  const [zaloOaStatus, setZaloOaStatus] = useState<"show" | "hide">("show");
  const [fbPublished, setFbPublished] = useState<boolean>(true);
  const [tiktokMode, setTiktokMode] = useState<"MEDIA_UPLOAD" | "DIRECT_POST">("MEDIA_UPLOAD");
  const [tiktokPrivacy, setTiktokPrivacy] = useState<string>("");
  const [tiktokCap, setTiktokCap] = useState<SocialCapability | null>(null);

  useEffect(() => {
    apiFetch<{ platforms?: Record<string, SocialCapability> }>(
      "/api/admin/social/capabilities"
    )
      .then((res) => setTiktokCap(res.platforms?.tiktok || null))
      .catch(() => setTiktokCap(null));
  }, []);

  useEffect(() => {
    const next: Record<string, number> = {};
    for (const plat of ["zalo_oa", "facebook_page", "tiktok"]) {
      const list = accounts.filter(
        (a) => a.platform === plat && a.is_active && a.status === "connected"
      );
      if (list.length > 0) next[plat] = list[0].id;
    }
    setAccountChoice((prev) => ({ ...next, ...prev }));
  }, [accounts]);

  // Unified post state
  const [posts, setPosts] = useState<SocialPost[]>([]);
  const [selectedPost, setSelectedPost] = useState<SocialPost | null>(null);
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [bodyText, setBodyText] = useState("");
  const [fbLink, setFbLink] = useState("");
  const mediaEditor = useSocialMedia();
  const { items: mediaItems, reset: setMediaItems, busy: uploadingMedia } = mediaEditor;
  const videoEditor = useSocialVideo();
  const [attachmentMode, setAttachmentMode] = useState<SocialAttachmentMode>("images");
  const [working, setWorking] = useState(false);

  // Dispatch outcome report (including instant QR for Zalo cá nhân!)
  const [results, setResults] = useState<ChannelDispatchResult[]>([]);

  // Schedule modal
  const [scheduleOpen, setScheduleOpen] = useState(false);
  const [scheduleDt, setScheduleDt] = useState("");

  // AI Modals
  const [aiCopyOpen, setAiCopyOpen] = useState(false);
  const [aiTopic, setAiTopic] = useState("");
  const [generatingCopy, setGeneratingCopy] = useState(false);

  const [aiImageOpen, setAiImageOpen] = useState(false);
  const [aiImagePrompt, setAiImagePrompt] = useState("");
  const [aiAspect, setAiAspect] = useState("1:1");
  const [generatingImage, setGeneratingImage] = useState(false);

  const loadRecentPosts = useCallback(async () => {
    try {
      const res = await apiFetch<{ items: SocialPost[] }>(
        "/api/admin/social/posts?limit=20"
      );
      setPosts(res.items || []);
    } catch {
      // ignore
    }
  }, []);

  const multiDraftKey = "sota_social_composer_draft_multi";
  const multiRestoringRef = useRef(false);

  const isMultiPostLocked = useCallback((post: SocialPost | null): boolean => {
    if (!post) return false;
    return (
      ["publishing", "cancelled"].includes(post.state) ||
      post.targets.some(
        (t) =>
          t.platform !== "zalo_personal" &&
          ["publishing", "published", "queued_in_inbox", "delete_queued"].includes(
            t.state
          )
      )
    );
  }, []);

  const deriveMultiFormSnapshot = useCallback((p: SocialPost) => {
    const zoaTarget = p.targets.find((t) => t.platform === "zalo_oa");
    const fbTarget = p.targets.find((t) => t.platform === "facebook_page");
    const ttTarget = p.targets.find((t) => t.platform === "tiktok");
    const snapChecked: Record<ChannelKey, boolean> =
      p.targets.length > 0
        ? {
            zalo_oa: p.targets.some((t) => t.platform === "zalo_oa"),
            zalo_personal: p.targets.some((t) => t.platform === "zalo_personal"),
            facebook_page: p.targets.some((t) => t.platform === "facebook_page"),
            tiktok: p.targets.some((t) => t.platform === "tiktok"),
          }
        : {
            zalo_oa: true,
            zalo_personal: true,
            facebook_page: true,
            tiktok: false,
          };
    return {
      title: p.title || "",
      description:
        typeof zoaTarget?.platform_payload?.description === "string"
          ? zoaTarget.platform_payload.description
          : "",
      bodyText: p.body_text || "",
      fbLink:
        typeof fbTarget?.platform_payload?.link === "string"
          ? fbTarget.platform_payload.link
          : "",
      zaloOaStatus: (
        String(zoaTarget?.platform_payload?.status || "show").toLowerCase() ===
        "hide"
          ? "hide"
          : "show"
      ) as "show" | "hide",
      fbPublished: fbTarget?.platform_payload?.published !== false,
      tiktokMode: (
        String(ttTarget?.platform_payload?.post_mode || "").toUpperCase() ===
        "DIRECT_POST"
          ? "DIRECT_POST"
          : "MEDIA_UPLOAD"
      ) as "MEDIA_UPLOAD" | "DIRECT_POST",
      tiktokPrivacy:
        typeof ttTarget?.platform_payload?.privacy_level === "string"
          ? ttTarget.platform_payload.privacy_level
          : "",
      checked: snapChecked,
      ...(() => {
        const split = splitMediaToImagesAndVideo(p.media || []);
        return {
          attachmentMode: split.mode,
          mediaItems: split.images,
          videoItem: split.video,
        };
      })(),
    };
  }, []);

  const loadPostIntoForm = useCallback(
    (p: SocialPost) => {
      const snap = deriveMultiFormSnapshot(p);
      setSelectedPost(p);
      setTitle(snap.title);
      setDescription(snap.description);
      setBodyText(snap.bodyText);
      setFbLink(snap.fbLink);
      setZaloOaStatus(snap.zaloOaStatus);
      setFbPublished(snap.fbPublished);
      setTiktokMode(snap.tiktokMode);
      setTiktokPrivacy(snap.tiktokPrivacy);
      setAttachmentMode(snap.attachmentMode);
      setMediaItems(snap.mediaItems);
      videoEditor.resetVideo(snap.videoItem);
      if (p.targets.length > 0) {
        setChecked(snap.checked);
      }
      setResults([]);
    },
    [deriveMultiFormSnapshot]
  );

  useEffect(() => {
    void loadRecentPosts();
  }, [loadRecentPosts]);

  const multiRestoreHelpersRef = useRef({
    isMultiPostLocked,
    loadPostIntoForm,
  });
  multiRestoreHelpersRef.current = {
    isMultiPostLocked,
    loadPostIntoForm,
  };

  // Restore active working draft strictly once on mount of #/social/multi while verifying DB freshness!
  useEffect(() => {
    let cancelled = false;
    multiRestoringRef.current = true;

    const applyParsedFields = (parsed: Record<string, unknown>) => {
      setTitle(String(parsed.title || ""));
      setDescription(
        typeof parsed.description === "string" ? parsed.description : ""
      );
      setBodyText(String(parsed.bodyText || ""));
      setFbLink(String(parsed.fbLink || ""));
      setZaloOaStatus(parsed.zaloOaStatus === "hide" ? "hide" : "show");
      setFbPublished(parsed.fbPublished !== false);
      setTiktokMode(
        parsed.tiktokMode === "DIRECT_POST" ? "DIRECT_POST" : "MEDIA_UPLOAD"
      );
      setTiktokPrivacy(
        typeof parsed.tiktokPrivacy === "string" ? parsed.tiktokPrivacy : ""
      );
      if (parsed.checked && typeof parsed.checked === "object") {
        setChecked((prev) => ({
          ...prev,
          ...(parsed.checked as Record<ChannelKey, boolean>),
        }));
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

    const restore = async () => {
      try {
        let parsed: Record<string, unknown> | null = null;
        try {
          const raw = window.sessionStorage.getItem(multiDraftKey);
          if (raw) {
            parsed = JSON.parse(raw) as Record<string, unknown>;
          }
        } catch {
          parsed = null;
        }
        if (!parsed) return;

        const cachedPid = Number(parsed.postId || 0);
        if (cachedPid > 0) {
          const freshPost = await apiFetch<SocialPost>(
            `/api/admin/social/posts/${cachedPid}`
          ).catch(() => null);
          if (cancelled) return;
          if (!freshPost || multiRestoreHelpersRef.current.isMultiPostLocked(freshPost)) {
            try {
              window.sessionStorage.removeItem(multiDraftKey);
            } catch {
              // ignore
            }
            return;
          }
          const freshFp = computeSocialPostFingerprint(freshPost);
          const dbUnchanged =
            !parsed.forceReloadFromDb &&
            typeof parsed.baseFingerprint === "string" &&
            parsed.baseFingerprint === freshFp &&
            String(parsed.baseUpdatedAt || "") ===
              String(freshPost.updated_at || "");
          if (parsed.isDirty === true && dbUnchanged) {
            setSelectedPost(freshPost);
            applyParsedFields(parsed);
          } else {
            multiRestoreHelpersRef.current.loadPostIntoForm(freshPost);
          }
          return;
        }

        const hasUnsaved =
          Boolean(String(parsed.title || "").trim()) ||
          Boolean(String(parsed.description || "").trim()) ||
          Boolean(String(parsed.bodyText || "").trim()) ||
          (Array.isArray(parsed.mediaItems) && parsed.mediaItems.length > 0) ||
          Boolean(
            parsed.videoItem &&
              typeof parsed.videoItem === "object" &&
              (parsed.videoItem as Record<string, unknown>).filename
          );
        if (hasUnsaved) {
          applyParsedFields(parsed);
        }
      } finally {
        if (!cancelled) {
          multiRestoringRef.current = false;
        }
      }
    };

    void restore();
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (multiRestoringRef.current) return;
    try {
      const hasAny =
        Boolean(title.trim()) ||
        Boolean(description.trim()) ||
        Boolean(bodyText.trim()) ||
        mediaItems.length > 0 ||
        Boolean(videoEditor.video);
      const isLockedPost = isMultiPostLocked(selectedPost);
      if ((!hasAny && !selectedPost) || isLockedPost) {
        window.sessionStorage.removeItem(multiDraftKey);
        return;
      }
      const currentSnapJson = JSON.stringify({
        title,
        description,
        bodyText,
        fbLink,
        zaloOaStatus,
        fbPublished,
        tiktokMode,
        tiktokPrivacy,
        checked,
        attachmentMode,
        mediaItems,
        videoItem: videoEditor.video,
      });
      const baseSnapJson = selectedPost
        ? JSON.stringify(deriveMultiFormSnapshot(selectedPost))
        : "";
      const isDirty = selectedPost ? currentSnapJson !== baseSnapJson : hasAny;
      window.sessionStorage.setItem(
        multiDraftKey,
        JSON.stringify({
          postId: selectedPost?.id || 0,
          baseUpdatedAt: selectedPost?.updated_at || "",
          baseFingerprint: selectedPost
            ? computeSocialPostFingerprint(selectedPost)
            : "",
          isDirty,
          title,
          description,
          bodyText,
          fbLink,
          zaloOaStatus,
          fbPublished,
          tiktokMode,
          tiktokPrivacy,
          checked,
          attachmentMode,
          mediaItems,
          videoItem: videoEditor.video,
        })
      );
    } catch {
      // ignore quota errors
    }
  }, [
    selectedPost,
    isMultiPostLocked,
    deriveMultiFormSnapshot,
    title,
    description,
    bodyText,
    fbLink,
    zaloOaStatus,
    fbPublished,
    tiktokMode,
    tiktokPrivacy,
    checked,
    attachmentMode,
    mediaItems,
    videoEditor.video,
  ]);

  const checkedList = CHANNEL_META.filter((c) => checked[c.key]);
  const allFourSelected = checkedList.length === 4;

  const toggleAllFour = () => {
    const nextVal = !allFourSelected;
    setChecked({
      zalo_oa: nextVal,
      zalo_personal: nextVal,
      facebook_page: nextVal,
      tiktok: nextVal,
    });
  };

  const resetForm = () => {
    try {
      window.sessionStorage.removeItem(multiDraftKey);
    } catch {
      // ignore
    }
    setSelectedPost(null);
    setTitle("");
    setDescription("");
    setBodyText("");
    setFbLink("");
    setZaloOaStatus("show");
    setFbPublished(true);
    setTiktokPrivacy("");
    setAttachmentMode("images");
    setMediaItems([]);
    videoEditor.resetVideo(null);
    setResults([]);
  };

  const handleDeleteRecentPost = async (p: SocialPost) => {
    const remotePublished = p.targets.filter(
      (t) => t.platform !== "zalo_personal" && t.state === "published"
    );
    const ok = await confirmAction({
      title: `Xóa bài viết #${p.id}`,
      description:
        remotePublished.length > 0
          ? "Bài viết này đã đăng lên kênh mạng xã hội. Hệ thống sẽ gửi lệnh gỡ bài qua API (nếu kênh hỗ trợ) và xóa khỏi danh sách."
          : "Bài viết sẽ được xóa khỏi danh sách, đồng thời thu hồi mã QR và hủy lịch hẹn chưa chạy.",
      confirmLabel: "Xóa bài viết",
      danger: true,
    });
    if (!ok) return;

    try {
      for (const t of remotePublished) {
        try {
          const delJob = await apiFetch<{ job_id: number }>(
            `/api/admin/social/targets/${t.id}/delete`,
            { method: "POST", json: { confirmed: true } }
          );
          for (let i = 0; i < 12; i += 1) {
            await new Promise((r) => window.setTimeout(r, 750));
            const jobInfo = await apiFetch<{ state: string }>(
              `/api/admin/social/jobs/${delJob.job_id}`
            );
            if (!["queued", "running"].includes(jobInfo.state)) break;
          }
        } catch (tErr) {
          if (
            !(
              tErr instanceof ApiError &&
              (tErr.code === "manual_required" || tErr.code === "unsupported")
            )
          ) {
            throw tErr;
          }
        }
      }

      await apiFetch(`/api/admin/social/posts/${p.id}?force_local=true`, {
        method: "DELETE",
      });
      invalidateSocialDraftCachesForPost(p.id, "deleted");
      toast.success(`Đã xóa bài viết #${p.id}`);
      if (selectedPost?.id === p.id) resetForm();
      await loadRecentPosts();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xóa được bài viết");
    }
  };

  const [dragMediaIndex, setDragMediaIndex] = useState<number | null>(null);
  const saveBasePost = async (): Promise<SocialPost> => {
    if (uploadingMedia || videoEditor.busy) {
      throw new Error("Vui lòng chờ tải ảnh/video hoàn tất trước khi lưu hoặc đăng.");
    }
    if (!bodyText.trim()) {
      throw new Error("Vui lòng nhập nội dung bài viết.");
    }
    const mediaPayload = buildCombinedMediaPayload(
      attachmentMode,
      mediaItems,
      videoEditor.video
    );
    const locked =
      selectedPost &&
      (["publishing", "cancelled"].includes(selectedPost.state) ||
        selectedPost.targets.some(
          (t) =>
            t.platform !== "zalo_personal" &&
            ["publishing", "published", "queued_in_inbox", "delete_queued"].includes(
              t.state
            )
        ));

    if (!selectedPost || locked) {
      const created = await apiFetch<SocialPost>("/api/admin/social/posts", {
        method: "POST",
        json: {
          title: title.trim() || null,
          body_text: bodyText.trim(),
          media: mediaPayload,
          state: "draft",
        },
      });
      setSelectedPost(created);
      return created;
    }

    const updated = await apiFetch<SocialPost>(
      `/api/admin/social/posts/${selectedPost.id}`,
      {
        method: "PATCH",
        json: {
          title: title.trim() || null,
          body_text: bodyText.trim(),
          media: mediaPayload,
        },
      }
    );
    setSelectedPost(updated);
    return updated;
  };

  const ensureChannelTarget = async (
    post: SocialPost,
    plat: ChannelKey,
    opts?: { allowUnboundDraft?: boolean }
  ): Promise<SocialTarget> => {
    const cleanBody = bodyText.trim();
    if (plat === "zalo_personal") {
      const existing = post.targets.find((t) => t.platform === "zalo_personal");
      if (existing) {
        if (
          ["manual_share_required", "manually_shared", "draft", "failed"].includes(
            existing.state
          )
        ) {
          return await apiFetch<SocialTarget>(
            `/api/admin/social/targets/${existing.id}`,
            {
              method: "PATCH",
              json: { platform_payload: { caption: cleanBody } },
            }
          );
        }
        return existing;
      }
      return await apiFetch<SocialTarget>(
        `/api/admin/social/posts/${post.id}/targets`,
        {
          method: "POST",
          json: {
            platform: "zalo_personal",
            social_account_id: 0,
            platform_payload: { caption: cleanBody },
          },
        }
      );
    }

    const accId = accountChoice[plat] || 0;
    if (accId <= 0 && !opts?.allowUnboundDraft) {
      throw new Error(
        `Chưa gắn Token cho ${plat}. Hãy thêm ở mục "Cấu hình API & Token".`
      );
    }

    let payload: Record<string, unknown> = {};
    if (plat === "zalo_oa") {
      const autoTitle = (title.trim() || cleanBody.split("\n")[0] || "Thông báo").slice(
        0,
        150
      );
      payload = {
        title: autoTitle,
        description: description.trim().slice(0, 300),
        body_text: cleanBody,
        status: zaloOaStatus,
        comment: "show",
      };
    } else if (plat === "facebook_page") {
      payload = {
        message: cleanBody,
        published: fbPublished,
        ...(fbLink.trim() ? { link: fbLink.trim() } : {}),
      };
    } else if (plat === "tiktok") {
      const isVid = attachmentMode === "video" && Boolean(videoEditor.video);
      payload = {
        post_mode: tiktokMode,
        ...(isVid
          ? { media_type: "VIDEO", caption: cleanBody.slice(0, 2200) }
          : {
              ...(mediaItems.some((m) => m.media_kind === "image")
                ? { media_type: "PHOTO" }
                : {}),
              ...(title.trim() ? { title: title.trim().slice(0, 90) } : {}),
              description: cleanBody.slice(0, 4000),
              caption: cleanBody.slice(0, 2200),
            }),
        ...(tiktokMode === "DIRECT_POST" && tiktokPrivacy
          ? { privacy_level: tiktokPrivacy }
          : {}),
      };
    }

    const existing =
      post.targets.find((t) => t.platform === plat && t.social_account_id === accId) ||
      post.targets.find((t) => t.platform === plat && t.social_account_id === 0);
    if (!existing) {
      return await apiFetch<SocialTarget>(
        `/api/admin/social/posts/${post.id}/targets`,
        {
          method: "POST",
          json: {
            platform: plat,
            social_account_id: accId,
            platform_payload: payload,
          },
        }
      );
    }
    if (["draft", "ready", "failed", "queued"].includes(existing.state)) {
      return await apiFetch<SocialTarget>(
        `/api/admin/social/targets/${existing.id}`,
        {
          method: "PATCH",
          json: {
            platform_payload: payload,
            social_account_id: accId,
          },
        }
      );
    }
    return existing;
  };

  const submitLockRef = useRef(false);

  const handleSaveDraftMulti = async () => {
    if (submitLockRef.current) return;
    submitLockRef.current = true;
    setWorking(true);
    try {
      if (selectedPost && !isMultiPostLocked(selectedPost)) {
        await cancelQueuedJobsForPost(selectedPost.id);
      }
      const post = await saveBasePost();
      for (const ch of checkedList) {
        await ensureChannelTarget(post, ch.key, { allowUnboundDraft: true });
      }
      const fresh = await apiFetch<SocialPost>(`/api/admin/social/posts/${post.id}`);
      loadPostIntoForm(fresh);
      invalidateSocialDraftCachesForPost(post.id, "updated", {
        exceptKey: multiDraftKey,
      });
      toast.success(`Đã lưu bài nháp #${post.id} (${checkedList.length} kênh)`);
      await loadRecentPosts();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu nháp thất bại");
    } finally {
      submitLockRef.current = false;
      setWorking(false);
    }
  };

  // ONE CLICK DISPATCH TO ALL CHECKED CHANNELS!
  const handleDispatchSelectedChannels = async () => {
    if (submitLockRef.current) return;
    if (checkedList.length === 0) {
      toast.error("Vui lòng tích chọn ít nhất 1 kênh mạng xã hội để đăng!");
      return;
    }
    if (uploadingMedia || videoEditor.busy) {
      toast.error("Vui lòng chờ tải ảnh/video hoàn tất trước khi đăng.");
      return;
    }
    if (!bodyText.trim()) {
      toast.error("Vui lòng nhập nội dung bài viết trước khi đăng.");
      return;
    }
    if (attachmentMode === "video" && !videoEditor.video) {
      toast.error(
        "Bạn đang chọn mục Video đính kèm nhưng chưa tải tệp video lên. Hãy chọn tệp video hoặc chuyển sang mục Hình ảnh."
      );
      return;
    }
    const isVideoMode = attachmentMode === "video" && Boolean(videoEditor.video);
    const readyImageCount = mediaItems.filter((m) => m.media_kind === "image").length;
    if (isVideoMode && videoEditor.video) {
      const preflight = evaluateVideoChannelsPreflight(
        videoEditor.video,
        checkedList.map((c) => c.key)
      );
      const blocked = preflight.filter((p) => !p.supported);
      if (blocked.length > 0) {
        toast.error(
          "Chưa thể gửi vì có kênh đã chọn không đáp ứng điều kiện Video: " +
            blocked.map((b) => `${b.label} (${b.reason})`).join(" • ")
        );
        return;
      }
    }
    if (checked.zalo_oa) {
      if (!description.trim()) {
        toast.error(ZALO_OA_SUMMARY_REQUIRED_MSG);
        return;
      }
      if (!isVideoMode && readyImageCount === 0) {
        toast.error(
          "Kênh Zalo OA bắt buộc đính kèm ít nhất 1 Hình ảnh làm Ảnh bìa (hoặc chọn đăng Video kèm Ảnh bìa 16:9). Hãy thêm ảnh hoặc bỏ tích Zalo OA."
        );
        return;
      }
    }
    if (checked.tiktok && !isVideoMode && readyImageCount === 0) {
      toast.error("Kênh TikTok bắt buộc đính kèm Video hoặc Hình ảnh. Hãy thêm media hoặc bỏ tích TikTok.");
      return;
    }
    if (checked.tiktok && tiktokMode === "DIRECT_POST" && !tiktokPrivacy) {
      toast.error(
        "Vui lòng tự chọn Quyền riêng tư cho kênh TikTok trước khi đăng trực tiếp (hoặc chuyển sang Gửi nháp vào TikTok Inbox)."
      );
      return;
    }
    submitLockRef.current = true;
    setWorking(true);
    const report: ChannelDispatchResult[] = [];
    try {
      const post = await saveBasePost();

      for (const ch of checkedList) {
        try {
          const target = await ensureChannelTarget(post, ch.key);
          if (ch.key === "zalo_personal") {
            const qrPkg = await apiFetch<SharePackageCreated>(
              `/api/admin/social/targets/${target.id}/share-package`,
              {
                method: "POST",
                json: { ttl_hours: 48, allow_mobile_confirm: true },
              }
            );
            report.push({
              platform: ch.key,
              label: ch.label,
              ok: true,
              summary: "Đã tạo Mã QR quét đăng trên điện thoại!",
              qr: qrPkg,
            });
          } else {
            const pubRes = await apiFetch<{ job_id: number }>(
              `/api/admin/social/targets/${target.id}/publish`,
              { method: "POST", json: { confirmed: true } }
            );
            report.push({
              platform: ch.key,
              label: ch.label,
              ok: true,
              summary: `Đã đưa vào hàng đợi xuất bản (Job #${pubRes.job_id})`,
            });
          }
        } catch (chErr) {
          report.push({
            platform: ch.key,
            label: ch.label,
            ok: false,
            summary:
              chErr instanceof Error
                ? chErr.message
                : "Chưa đủ điều kiện đăng tự động",
          });
        }
      }

      setResults(report);
      const okCount = report.filter((r) => r.ok).length;
      if (okCount > 0) {
        toast.success(`Đã xử lý thành công ${okCount}/${report.length} kênh đã chọn!`);
      } else {
        toast.info("Đã lưu bài nháp; kiểm tra thông báo từng kênh ở cột bên phải.");
      }
      const fresh = await apiFetch<SocialPost>(`/api/admin/social/posts/${post.id}`);
      setSelectedPost(fresh);
      invalidateSocialDraftCachesForPost(post.id, "dispatched");
      await loadRecentPosts();
      void refreshHealth(false);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể xử lý bài đăng");
    } finally {
      submitLockRef.current = false;
      setWorking(false);
    }
  };

  const handleScheduleSelectedChannels = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!scheduleDt || submitLockRef.current) return;
    if (uploadingMedia || videoEditor.busy) {
      toast.error("Vui lòng chờ tải ảnh/video hoàn tất trước khi hẹn giờ.");
      return;
    }
    if (!bodyText.trim()) {
      toast.error("Vui lòng nhập nội dung bài viết trước khi hẹn giờ.");
      return;
    }
    if (attachmentMode === "video" && !videoEditor.video) {
      toast.error(
        "Bạn đang chọn mục Video đính kèm nhưng chưa tải tệp video lên. Hãy chọn tệp video hoặc chuyển sang mục Hình ảnh."
      );
      return;
    }
    const oauthChecked = checkedList.filter((c) => c.key !== "zalo_personal");
    if (oauthChecked.length === 0) {
      toast.error("Vui lòng tích chọn ít nhất 1 kênh OAuth (Zalo OA, Facebook Fanpage hoặc TikTok) để hẹn giờ đăng tự động.");
      return;
    }
    const isVideoMode = attachmentMode === "video" && Boolean(videoEditor.video);
    const readyImageCount = mediaItems.filter((m) => m.media_kind === "image").length;
    if (isVideoMode && videoEditor.video) {
      const oauthKeys = oauthChecked.map((c) => c.key);
      const preflight = evaluateVideoChannelsPreflight(videoEditor.video, oauthKeys);
      const blocked = preflight.filter((p) => !p.supported);
      if (blocked.length > 0) {
        toast.error(
          "Chưa thể hẹn giờ vì có kênh không đáp ứng điều kiện Video: " +
            blocked.map((b) => `${b.label} (${b.reason})`).join(" • ")
        );
        return;
      }
    }
    if (checked.zalo_oa) {
      if (!description.trim()) {
        toast.error(ZALO_OA_SUMMARY_REQUIRED_MSG);
        return;
      }
      if (!isVideoMode && readyImageCount === 0) {
        toast.error(
          "Kênh Zalo OA bắt buộc đính kèm ít nhất 1 Hình ảnh làm Ảnh bìa (hoặc chọn đăng Video kèm Ảnh bìa 16:9). Hãy thêm ảnh hoặc bỏ tích Zalo OA."
        );
        return;
      }
    }
    if (checked.tiktok && !isVideoMode && readyImageCount === 0) {
      toast.error("Kênh TikTok bắt buộc đính kèm Video hoặc Hình ảnh. Hãy thêm media hoặc bỏ tích TikTok.");
      return;
    }
    if (checked.tiktok && tiktokMode === "DIRECT_POST" && !tiktokPrivacy) {
      toast.error(
        "Vui lòng tự chọn Quyền riêng tư cho kênh TikTok trước khi hẹn giờ đăng trực tiếp (hoặc chuyển sang Gửi nháp vào TikTok Inbox)."
      );
      return;
    }
    submitLockRef.current = true;
    setWorking(true);
    try {
      const post = await saveBasePost();
      const selectedOAuthKeys = new Set(oauthChecked.map((c) => c.key));
      // If user unchecked a previously scheduled channel on this draft, cancel its queued job first!
      for (const existingTarget of post.targets || []) {
        if (
          existingTarget.platform !== "zalo_personal" &&
          !selectedOAuthKeys.has(existingTarget.platform) &&
          existingTarget.state === "queued" &&
          existingTarget.active_job?.state === "queued"
        ) {
          await apiFetch(`/api/admin/social/jobs/${existingTarget.active_job.job_id}/cancel`, {
            method: "POST",
          }).catch(() => {});
        }
      }
      const targetIdsToSchedule: number[] = [];
      for (const ch of oauthChecked) {
        const ensuredTarget = await ensureChannelTarget(post, ch.key);
        targetIdsToSchedule.push(ensuredTarget.id);
      }
      const iso = toLocalIsoWithOffset(scheduleDt);
      const res = await apiFetch<{ jobs: Array<{ job_id: number }> }>(
        `/api/admin/social/posts/${post.id}/schedule`,
        {
          method: "POST",
          json: {
            scheduled_at: iso,
            confirmed: true,
            target_ids: targetIdsToSchedule,
          },
        }
      );
      const freshScheduled = await apiFetch<SocialPost>(
        `/api/admin/social/posts/${post.id}`
      );
      loadPostIntoForm(freshScheduled);
      invalidateSocialDraftCachesForPost(post.id, "updated", {
        exceptKey: multiDraftKey,
      });
      toast.success(`Đã lên lịch đăng cho ${res.jobs?.length || 0} kênh OAuth!`);
      setScheduleOpen(false);
      await loadRecentPosts();
      void refreshHealth(false);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Hẹn giờ thất bại");
    } finally {
      submitLockRef.current = false;
      setWorking(false);
    }
  };

  const handleAiGenerateCopy = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiTopic.trim()) return;
    setGeneratingCopy(true);
    try {
      const isSelectedLocked =
        selectedPost &&
        (["scheduled", "publishing", "cancelled"].includes(selectedPost.state) ||
          selectedPost.targets.some(
            (t) =>
              t.platform !== "zalo_personal" &&
              ["publishing", "published", "queued_in_inbox", "delete_queued"].includes(
                t.state
              )
          ));
      let pid = !isSelectedLocked ? selectedPost?.id : undefined;
      if (!pid) {
        const created = await apiFetch<SocialPost>("/api/admin/social/posts", {
          method: "POST",
          json: {
            title: title.trim() || aiTopic.trim().slice(0, 140),
            body_text: bodyText.trim() || aiTopic.trim(),
            media: buildCombinedMediaPayload(attachmentMode, mediaItems, videoEditor.video),
            state: "draft",
          },
        });
        pid = created.id;
        setSelectedPost(created);
      }
      const res = await apiFetch<{
        suggestions: Record<
          string,
          { title?: string | null; caption: string; hashtags: string[] }
        >;
      }>(`/api/admin/social/posts/${pid}/generate-copy`, {
        method: "POST",
        json: {
          topic: aiTopic.trim(),
          language: "vi",
          platforms: checkedList.length > 0 ? checkedList.map((c) => c.key) : ["facebook_page"],
        },
      });
      const suggestionsMap = res.suggestions || {};
      const allSugs = Object.values(suggestionsMap);
      if (allSugs.length > 0) {
        const bestTitle = (
          suggestionsMap.zalo_oa?.title ||
          suggestionsMap.tiktok?.title ||
          allSugs.find((s) => s.title && s.title.trim())?.title ||
          title
        ).slice(0, 150);
        if (bestTitle) setTitle(bestTitle);

        const primarySug =
          suggestionsMap.facebook_page ||
          suggestionsMap.zalo_oa ||
          suggestionsMap.zalo_personal ||
          allSugs[0];
        const baseCaption = (primarySug?.caption || "").trim();
        const captionLower = baseCaption.toLowerCase();
        const mergedTags: string[] = [];
        const seenTags = new Set<string>();
        for (const s of allSugs) {
          for (const tag of s.hashtags || []) {
            const cleanTag = tag.trim();
            const low = cleanTag.toLowerCase();
            if (cleanTag && !seenTags.has(low) && !captionLower.includes(low)) {
              seenTags.add(low);
              mergedTags.push(cleanTag);
            }
          }
        }
        const tagsSuffix = mergedTags.length > 0 ? `\n\n${mergedTags.slice(0, 6).join(" ")}` : "";
        const nextBody = `${baseCaption}${tagsSuffix}`;
        setBodyText(nextBody);

        // Immediately update the draft in DB (stays 'draft', never auto-publishes!)
        // so navigating to another page and returning never shows the initial prompt!
        const updatedDraft = await apiFetch<SocialPost>(`/api/admin/social/posts/${pid}`, {
          method: "PATCH",
          json: {
            title: bestTitle.trim() || null,
            body_text: nextBody.trim(),
            media: buildCombinedMediaPayload(attachmentMode, mediaItems, videoEditor.video),
          },
        });
        setSelectedPost(updatedDraft);
        invalidateSocialDraftCachesForPost(pid, "updated", {
          exceptKey: multiDraftKey,
        });

        toast.success("AI đã soạn và lưu nháp nội dung chung — hãy duyệt trước khi đăng!");
        setAiCopyOpen(false);
        void loadRecentPosts();
      }
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không gọi được AI");
    } finally {
      setGeneratingCopy(false);
    }
  };

  const handleAiGenerateImage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!aiImagePrompt.trim()) return;
    setGeneratingImage(true);
    try {
      const isSelectedLocked =
        selectedPost &&
        (["scheduled", "publishing", "cancelled"].includes(selectedPost.state) ||
          selectedPost.targets.some(
            (t) =>
              t.platform !== "zalo_personal" &&
              ["publishing", "published", "queued_in_inbox", "delete_queued"].includes(
                t.state
              )
          ));
      let pid = !isSelectedLocked ? selectedPost?.id : undefined;
      if (!pid) {
        const created = await apiFetch<SocialPost>("/api/admin/social/posts", {
          method: "POST",
          json: {
            title: title.trim() || null,
            body_text: bodyText.trim() || aiImagePrompt.trim(),
            media: buildCombinedMediaPayload("images", mediaItems, null),
            state: "draft",
          },
        });
        pid = created.id;
        setSelectedPost(created);
      }
      const res = await apiFetch<{ media: { bucket: string; filename: string } }>(
        `/api/admin/social/posts/${pid}/generate-image`,
        {
          method: "POST",
          json: {
            prompt: aiImagePrompt.trim(),
            aspect_ratio: aiAspect,
            attach_to_post: true,
          },
        }
      );
      setAttachmentMode("images");
      setMediaItems((prev) =>
        [
          ...prev,
          { bucket: res.media.bucket, filename: res.media.filename, media_kind: "image" as const },
        ].slice(0, 10)
      );
      invalidateSocialDraftCachesForPost(pid, "updated", {
        exceptKey: multiDraftKey,
      });
      toast.success("AI đã tạo ảnh thật và đính kèm vào bài!");
      setAiImageOpen(false);
      setAiImagePrompt("");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể sinh ảnh AI");
    } finally {
      setGeneratingImage(false);
    }
  };

  return (
    <>
      {health && health.alerts && health.alerts.length > 0 && (
        <div className="mb-5">
          <SocialHealthAlertBanner
            health={health}
            checking={checkingHealth}
            onRefresh={() => void refreshHealth(true)}
          />
        </div>
      )}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* LEFT 7 COLS: CHECKBOXES + UNIFIED COMPOSER */}
      <div className="lg:col-span-7 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-5">
        {/* Step 1: 4 Big Checkboxes */}
        <div className="space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-extrabold text-slate-900">
              Chọn kênh đăng ({checkedList.length}/4)
            </h2>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={toggleAllFour}
                className="rounded-xl border border-sky-200 bg-sky-50 px-3 py-1.5 text-xs font-bold text-[#0284C7] hover:bg-sky-100"
              >
                {allFourSelected ? "Bỏ chọn tất cả" : "✓ Chọn cả 4 kênh"}
              </button>
              <button
                type="button"
                onClick={resetForm}
                className="rounded-xl border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-600 hover:bg-slate-50"
              >
                + Bài mới
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3.5">
            {CHANNEL_META.map((ch) => {
              const isSelected = checked[ch.key];
              const connectedForPlat =
                ch.key === "zalo_personal"
                  ? []
                  : accounts.filter(
                      (a) =>
                        a.platform === ch.key &&
                        a.is_active &&
                        a.status === "connected"
                    );

              return (
                <div
                  key={ch.key}
                  role="checkbox"
                  aria-checked={isSelected}
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === " " || e.key === "Enter") {
                      e.preventDefault();
                      setChecked((prev) => ({ ...prev, [ch.key]: !prev[ch.key] }));
                    }
                  }}
                  onClick={() =>
                    setChecked((prev) => ({ ...prev, [ch.key]: !prev[ch.key] }))
                  }
                  className={`group relative cursor-pointer rounded-2xl border-2 p-4 transition-all duration-150 select-none ${
                    isSelected
                      ? ch.activeCardClass
                      : "border-slate-200/90 bg-white hover:border-slate-300 hover:shadow-xs opacity-85 hover:opacity-100"
                  }`}
                >
                  {/* Top Row: Brand Logo + Title + Custom Check Pill */}
                  <div className="flex items-start justify-between gap-2.5">
                    <div className="flex items-center gap-3 min-w-0 flex-1 text-left">
                      <PlatformBrandLogo platform={ch.key} size={42} />
                      <div className="min-w-0 flex-1">
                        <p className="text-sm font-extrabold text-slate-900 leading-snug">
                          {ch.label}
                        </p>
                        <span className="mt-0.5 inline-block rounded-md bg-slate-100/90 px-1.5 py-0.5 text-[10px] font-bold text-slate-500">
                          {ch.tag}
                        </span>
                      </div>
                    </div>

                    {/* Custom Animated Check Circle */}
                    <span
                      className={`flex h-6 w-6 shrink-0 items-center justify-center rounded-full border-2 transition-all duration-150 ${
                        isSelected
                          ? ch.activeCheckClass
                          : "border-slate-300 bg-slate-50 text-transparent group-hover:border-slate-400"
                      }`}
                    >
                      <Check className="w-3.5 h-3.5 stroke-[3]" />
                    </span>
                  </div>

                  {/* Bottom Row: Account Picker or Ready Status */}
                  <div
                    className="mt-3 pt-2.5 border-t border-slate-200/70 text-xs"
                    onClick={(e) => e.stopPropagation()}
                  >
                    {ch.key === "zalo_personal" ? (
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 text-emerald-700 font-bold text-[11px]">
                          <span className="h-2 w-2 rounded-full bg-emerald-500" />
                          Sẵn sàng tạo Mã QR quét ngay
                        </span>
                      </div>
                    ) : connectedForPlat.length > 0 ? (
                      <select
                        value={accountChoice[ch.key] || connectedForPlat[0].id}
                        onChange={(e) =>
                          setAccountChoice((p) => ({
                            ...p,
                            [ch.key]: Number(e.target.value),
                          }))
                        }
                        className="w-full rounded-xl border border-slate-200 bg-white/95 px-2.5 py-1.5 text-xs font-bold text-slate-800 shadow-2xs focus:border-[#1267CC] focus:outline-none"
                      >
                        {connectedForPlat.map((acc) => (
                          <option key={acc.id} value={acc.id}>
                            ✓ {acc.display_name}
                          </option>
                        ))}
                      </select>
                    ) : (
                      <div className="flex items-center justify-between">
                        <span className="inline-flex items-center gap-1.5 text-amber-700 font-semibold text-[11px]">
                          <span className="h-2 w-2 rounded-full bg-amber-400" />
                          Chưa gắn Token kênh
                        </span>
                        <button
                          type="button"
                          onClick={() => navigate("/social/config")}
                          className="shrink-0 whitespace-nowrap rounded-lg bg-white border border-slate-200 px-2.5 py-1 text-[11px] font-bold text-[#1267CC] hover:bg-blue-50 hover:border-blue-200 transition"
                        >
                          + Thêm Token
                        </button>
                      </div>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Step 2: Unified Content Form */}
        <div className="space-y-4 pt-2 border-t border-slate-100">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-base font-extrabold text-slate-900">
              Nội dung bài viết
            </h2>
            <div className="flex items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setAiTopic(title || bodyText.slice(0, 120));
                  setAiCopyOpen(true);
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-violet-200 bg-violet-50 px-3 py-1.5 text-xs font-bold text-violet-800 hover:bg-violet-100"
              >
                <Sparkles className="w-3.5 h-3.5" /> AI Soạn nội dung
              </button>
              <button
                type="button"
                onClick={() => setAiImageOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-sky-200 bg-sky-50 px-3 py-1.5 text-xs font-bold text-sky-800 hover:bg-sky-100"
              >
                <ImagePlus className="w-3.5 h-3.5" /> AI Tạo ảnh
              </button>
            </div>
          </div>

          <div>
            <label className="block text-xs font-bold text-slate-700 mb-1">
              Tiêu đề bài viết
            </label>
            <input
              type="text"
              maxLength={150}
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="VD: THÔNG BÁO LỊCH NGHỈ LỄ TẾT DƯƠNG LỊCH 2027..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold text-slate-900 focus:border-[#1267CC] focus:outline-none"
            />
          </div>

          <div>
            <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
              <label className="text-xs font-bold text-slate-700">
                Tóm tắt ngắn / Sapô{" "}
                {checked.zalo_oa && (
                  <span
                    className="text-rose-600"
                    title="Bắt buộc trước khi đăng hoặc hẹn giờ Zalo OA; có thể để trống khi Lưu nháp"
                  >
                    *
                  </span>
                )}
                <span className="ml-1.5 font-normal text-[11px] text-slate-500">
                  {checked.zalo_oa
                    ? "(Mặc định trống • Bắt buộc khi đăng/hẹn giờ Zalo OA, có thể lưu nháp trống)"
                    : "(Mặc định trống • Dành cho kênh Zalo OA)"}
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
              placeholder="Mặc định để trống. Nhập tay hoặc nhấn 'Tự trích từ nội dung' khi đăng lên Zalo OA..."
              className="w-full rounded-xl border border-slate-300 p-3 text-xs text-slate-800 focus:border-[#1267CC] focus:outline-none"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-bold text-slate-700">
                Nội dung bài đăng & Hashtag <span className="text-rose-600">*</span>
              </label>
              <span className="text-[11px] text-slate-400">{bodyText.length} ký tự</span>
            </div>
            <textarea
              rows={8}
              value={bodyText}
              onChange={(e) => setBodyText(e.target.value)}
              placeholder="Nhập nội dung bài viết dùng chung cho các kênh đã tích chọn..."
              className="w-full rounded-xl border border-slate-300 p-3.5 text-sm leading-relaxed text-slate-800 focus:border-[#1267CC] focus:outline-none"
            />
          </div>

          {(checked.zalo_oa || checked.facebook_page || checked.tiktok) && (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              {checked.zalo_oa && (
                <div className={checked.facebook_page && checked.tiktok ? "sm:col-span-2" : ""}>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Chế độ đăng Zalo OA
                  </label>
                  <select
                    value={zaloOaStatus}
                    onChange={(e) =>
                      setZaloOaStatus(e.target.value === "hide" ? "hide" : "show")
                    }
                    className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-bold text-slate-800"
                  >
                    <option value="show">🌐 Xuất bản luôn (Hiển thị công khai trên Zalo OA)</option>
                    <option value="hide">👁️‍🗨️ Đăng ẩn trên Zalo OA (Lưu ẩn / Bật hiện sau)</option>
                  </select>
                </div>
              )}
              {checked.facebook_page && (
                <>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">
                      Chế độ đăng Facebook Fanpage
                    </label>
                    <select
                      value={fbPublished ? "public" : "hidden"}
                      onChange={(e) => setFbPublished(e.target.value !== "hidden")}
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-bold text-slate-800"
                    >
                      <option value="public">🌐 Đăng công khai (Hiển thị ngay trên Fanpage)</option>
                      <option value="hidden">🔒 Đăng ẩn / Riêng tư Admin (Chỉ Admin thấy)</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">
                      Link đính kèm Fanpage (Tùy chọn)
                    </label>
                    <input
                      type="url"
                      value={fbLink}
                      onChange={(e) => setFbLink(e.target.value)}
                      placeholder="https://titkul.vn/..."
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs"
                    />
                  </div>
                </>
              )}
              {checked.tiktok && (
                <>
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">
                      Chế độ TikTok
                    </label>
                    <select
                      value={tiktokMode}
                      onChange={(e) =>
                        setTiktokMode(e.target.value as "MEDIA_UPLOAD" | "DIRECT_POST")
                      }
                      className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-bold"
                    >
                      <option value="MEDIA_UPLOAD">📥 Gửi nháp vào TikTok Inbox</option>
                      <option value="DIRECT_POST">📤 Đăng trực tiếp lên kênh TikTok</option>
                    </select>
                  </div>

                  {tiktokMode === "DIRECT_POST" && (
                    <div>
                      <label className="block text-xs font-bold text-slate-700 mb-1">
                        Quyền riêng tư TikTok <span className="text-rose-600">*</span>
                      </label>
                      <select
                        value={tiktokPrivacy}
                        onChange={(e) => setTiktokPrivacy(e.target.value)}
                        className={`w-full rounded-xl border px-3 py-2 text-xs font-bold ${
                          !tiktokPrivacy
                            ? "border-amber-400 bg-amber-50/40 text-slate-800"
                            : "border-slate-300 bg-white text-slate-900"
                        }`}
                      >
                        <option value="">-- Vui lòng chọn quyền riêng tư --</option>
                        <option value="SELF_ONLY">Chỉ mình tôi (Riêng tư — SELF_ONLY)</option>
                        <option
                          value="PUBLIC_TO_EVERYONE"
                          disabled={tiktokCap !== null && !tiktokCap.audit_approved}
                        >
                          Công khai với mọi người{" "}
                          {tiktokCap !== null && !tiktokCap.audit_approved
                            ? "(Cần App qua TikTok Audit)"
                            : ""}
                        </option>
                        <option
                          value="FOLLOWER_OF_CREATOR"
                          disabled={tiktokCap !== null && !tiktokCap.audit_approved}
                        >
                          Người theo dõi{" "}
                          {tiktokCap !== null && !tiktokCap.audit_approved
                            ? "(Cần App qua TikTok Audit)"
                            : ""}
                        </option>
                        <option
                          value="MUTUAL_FOLLOW_FRIENDS"
                          disabled={tiktokCap !== null && !tiktokCap.audit_approved}
                        >
                          Bạn bè theo dõi chung{" "}
                          {tiktokCap !== null && !tiktokCap.audit_approved
                            ? "(Cần App qua TikTok Audit)"
                            : ""}
                        </option>
                      </select>
                    </div>
                  )}
                </>
              )}
            </div>
          )}

          {/* SECTION 1: IMAGE ATTACHMENTS (F1 — Strictly separated from Video!) */}
          <SocialMediaEditor
            editor={mediaEditor}
            platform={checked.zalo_oa ? "zalo_oa" : undefined}
            isZaloOa={Boolean(checked.zalo_oa)}
            isFacebookPage={Boolean(checked.facebook_page)}
            allowVideo={false}
            disabled={working || (attachmentMode === "video" && Boolean(videoEditor.video))}
            lockReason={
              attachmentMode === "video" && videoEditor.video
                ? "Đang bật chế độ Đăng Video ở mục bên dưới — bộ ảnh bên trên không gửi lẫn cùng video (bấm 'Chuyển về đăng Bộ ảnh' hoặc 'Xóa video' ở mục Video nếu muốn đăng bài ảnh)."
                : undefined
            }
          />

          {/* SECTION 2: DEDICATED VIDEO SECTION (F2 — No Cloudflare R2, separated from Images!) */}
          <SocialVideoSection
            videoEditor={videoEditor}
            mode={attachmentMode}
            onModeChange={setAttachmentMode}
            hasGalleryImages={mediaItems.length > 0}
            activeChannels={checkedList.map((c) => c.key)}
            disabled={working}
          />

          {/* TikTok Preflight Warnings on Multi-Channel */}
          {checked.tiktok &&
            !(attachmentMode === "video" && Boolean(videoEditor.video)) &&
            mediaItems.filter((m) => m.media_kind === "image").length === 0 && (
              <div
                role="alert"
                className="rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950 flex items-start gap-2.5"
              >
                <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-extrabold">
                    Cảnh báo Preflight TikTok: Chưa có Hình ảnh hoặc Video đính kèm
                  </p>
                  <p className="mt-0.5 leading-relaxed">
                    TikTok không hỗ trợ bài đăng chỉ có chữ. Hãy đính kèm{" "}
                    <strong>1 Video</strong> (gửi thẳng <code>FILE_UPLOAD</code> không cần R2 / verified domain) hoặc{" "}
                    <strong>Hình ảnh</strong>, hoặc bỏ tích kênh TikTok trước khi gửi.
                  </p>
                </div>
              </div>
            )}

          {checked.tiktok && tiktokMode === "DIRECT_POST" && !tiktokPrivacy && (
            <div className="rounded-xl border border-amber-300 bg-amber-50/70 px-3.5 py-2 text-xs font-semibold text-amber-900 flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0" />
              <span>
                Bạn đang chọn <strong>Đăng trực tiếp TikTok</strong> — vui lòng chọn{" "}
                <strong>Quyền riêng tư TikTok</strong> ở trên trước khi gửi hoặc hẹn giờ.
              </span>
            </div>
          )}

          {/* Footer Submit */}
          <div className="flex flex-wrap items-center justify-between gap-3 pt-3 border-t border-slate-100">
            <button
              type="button"
              disabled={working}
              onClick={() => void handleSaveDraftMulti()}
              className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-4 py-2.5 text-xs font-bold text-slate-700 hover:bg-slate-50"
            >
              <Save className="w-4 h-4 text-slate-500" /> Lưu nháp
            </button>

            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                disabled={
                  working ||
                  (checked.tiktok &&
                    ((!(attachmentMode === "video" && Boolean(videoEditor.video)) &&
                      mediaItems.filter((m) => m.media_kind === "image").length === 0) ||
                      (tiktokMode === "DIRECT_POST" && !tiktokPrivacy)))
                }
                onClick={() => setScheduleOpen(true)}
                className="inline-flex items-center gap-1.5 rounded-xl border border-blue-200 bg-blue-50 px-4 py-2.5 text-xs font-bold text-[#1267CC] hover:bg-blue-100 disabled:opacity-50"
              >
                <CalendarClock className="w-4 h-4" /> Hẹn giờ
              </button>

              <button
                type="button"
                disabled={
                  working ||
                  checkedList.length === 0 ||
                  (checked.tiktok &&
                    ((!(attachmentMode === "video" && Boolean(videoEditor.video)) &&
                      mediaItems.filter((m) => m.media_kind === "image").length === 0) ||
                      (tiktokMode === "DIRECT_POST" && !tiktokPrivacy)))
                }
                onClick={() => void handleDispatchSelectedChannels()}
                className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-6 py-3 text-xs sm:text-sm font-extrabold text-white shadow-md hover:from-[#0369A1] hover:to-[#0284C7] disabled:opacity-50"
              >
                {working ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Send className="w-4 h-4" />
                )}
                Đăng / Tạo QR cho {checkedList.length} kênh đã chọn
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* RIGHT 5 COLS: PER-CHANNEL RESULTS (INCLUDING QR) + RECENT MULTI POSTS */}
      <div className="lg:col-span-5 space-y-5">
        {results.length > 0 && (
          <div className="rounded-2xl border-2 border-[#1267CC]/30 bg-white p-5 shadow-sm space-y-4">
            <h3 className="text-sm font-extrabold text-slate-900">
              Kết quả xử lý {results.length} kênh vừa chọn
            </h3>
            <div className="space-y-3">
              {results.map((r) => (
                <div
                  key={r.platform}
                  className={`rounded-xl border p-3.5 text-xs space-y-2 ${
                    r.ok
                      ? "border-emerald-200 bg-emerald-50/50"
                      : "border-amber-200 bg-amber-50/60"
                  }`}
                >
                  <div className="flex items-center justify-between">
                    <span className="font-extrabold text-slate-900">{r.label}</span>
                    <Badge tone={r.ok ? "green" : "amber"}>
                      {r.ok ? "Thành công" : "Cần kiểm tra"}
                    </Badge>
                  </div>
                  <p className="text-slate-700">{r.summary}</p>

                  {r.qr && (
                    <div className="flex flex-col items-center text-center bg-white rounded-xl border border-slate-200 p-3 space-y-2">
                      <img
                        src={toSameOriginSharePath(r.qr.qr_png_url)}
                        alt="Zalo Personal QR"
                        referrerPolicy="no-referrer"
                        className="h-44 w-44 rounded-xl border border-slate-200 p-2"
                      />
                      <div className="w-full flex items-center gap-1.5">
                        <input
                          type="text"
                          readOnly
                          value={r.qr.share_url}
                          className="flex-1 rounded-lg border border-slate-300 px-2 py-1 text-[11px] font-mono"
                        />
                        <button
                          type="button"
                          onClick={() => {
                            void navigator.clipboard.writeText(r.qr!.share_url);
                            toast.success("Đã sao chép liên kết chia sẻ Zalo");
                          }}
                          className="rounded-lg bg-[#1267CC] px-2.5 py-1 text-xs font-bold text-white"
                        >
                          <Copy className="w-3.5 h-3.5" />
                        </button>
                      </div>
                      <a
                        href={r.qr.share_url}
                        target="_blank"
                        rel="noreferrer"
                        className="inline-flex items-center gap-1 font-bold text-[#1267CC] hover:underline"
                      >
                        Mở trang chia sẻ di động <ExternalLink className="w-3 h-3" />
                      </a>
                    </div>
                  )}
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Recent Shared / Multi Posts */}
        <div className="rounded-2xl border border-slate-200 bg-white shadow-xs overflow-hidden">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
            <h3 className="text-sm font-extrabold text-slate-900">
              Bài soạn gần đây ({posts.length})
            </h3>
            <button
              type="button"
              onClick={() => void loadRecentPosts()}
              className="rounded-lg border border-slate-200 p-1.5 text-slate-600 hover:bg-slate-50"
            >
              <RefreshCw className="w-3.5 h-3.5" />
            </button>
          </div>
          <div className="divide-y divide-slate-100 max-h-[520px] overflow-y-auto">
            {posts.length === 0 ? (
              <p className="p-8 text-center text-xs text-slate-400">
                Chưa có bài viết nào. Hãy tích chọn kênh và soạn bài bên trái!
              </p>
            ) : (
              posts.map((p) => (
                <div
                  key={p.id}
                  onClick={() => loadPostIntoForm(p)}
                  className={`cursor-pointer w-full text-left p-4 hover:bg-slate-50 transition ${
                    selectedPost?.id === p.id
                      ? "bg-blue-50/50 border-l-4 border-l-[#1267CC]"
                      : ""
                  }`}
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[11px] font-mono text-slate-400">#{p.id}</span>
                    <div className="flex flex-wrap items-center gap-1">
                      {p.targets.map((t) => (
                        <Badge key={t.id} tone="blue">
                          {t.platform === "zalo_oa"
                            ? "Zalo OA"
                            : t.platform === "zalo_personal"
                            ? "Zalo QR"
                            : t.platform === "facebook_page"
                            ? "Fanpage"
                            : "TikTok"}
                        </Badge>
                      ))}
                      <button
                        type="button"
                        title="Xóa bài viết"
                        onClick={(e) => {
                          e.stopPropagation();
                          void handleDeleteRecentPost(p);
                        }}
                        className="ml-1 rounded-lg p-1 text-slate-400 hover:bg-rose-50 hover:text-rose-600 transition"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                  <p className="mt-1 text-xs font-bold text-slate-900 line-clamp-1">
                    {p.title || p.body_text.slice(0, 75)}
                  </p>
                  <p className="mt-0.5 text-xs text-slate-500 line-clamp-2">
                    {p.body_text}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>
      </div>

      {/* AI Copy Modal */}
      <Modal
        open={aiCopyOpen}
        onClose={() => setAiCopyOpen(false)}
        title="AI Soạn Bài Viết Chung Đa Kênh"
      >
        <form onSubmit={handleAiGenerateCopy} className="space-y-4">
          <textarea
            rows={3}
            required
            value={aiTopic}
            onChange={(e) => setAiTopic(e.target.value)}
            placeholder="Nhập chủ đề hoặc ý chính cần viết..."
            className="w-full rounded-xl border border-slate-300 p-3 text-xs"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setAiCopyOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold"
            >
              Đóng
            </button>
            <button
              type="submit"
              disabled={generatingCopy}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 text-xs font-bold text-white"
            >
              {generatingCopy && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Tạo nội dung
            </button>
          </div>
        </form>
      </Modal>

      {/* AI Image Modal */}
      <Modal
        open={aiImageOpen}
        onClose={() => setAiImageOpen(false)}
        title="AI Sinh Ảnh Thật Đính Kèm Bài"
      >
        <form onSubmit={handleAiGenerateImage} className="space-y-4">
          <textarea
            rows={3}
            required
            value={aiImagePrompt}
            onChange={(e) => setAiImagePrompt(e.target.value)}
            placeholder="Mô tả hình ảnh muốn AI vẽ..."
            className="w-full rounded-xl border border-slate-300 p-3 text-xs"
          />
          <select
            value={aiAspect}
            onChange={(e) => setAiAspect(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3 py-2 text-xs font-bold"
          >
            <option value="1:1">1:1 (Vuông đa năng)</option>
            <option value="16:9">16:9 (Ngang)</option>
            <option value="9:16">9:16 (Dọc)</option>
          </select>
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setAiImageOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={generatingImage}
              className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-5 py-2 text-xs font-bold text-white"
            >
              {generatingImage && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Tạo ảnh
            </button>
          </div>
        </form>
      </Modal>

      {/* Schedule Modal */}
      <Modal
        open={scheduleOpen}
        onClose={() => setScheduleOpen(false)}
        title="Hẹn giờ đăng cho các kênh OAuth đã chọn"
      >
        <form onSubmit={handleScheduleSelectedChannels} className="space-y-4">
          <input
            type="datetime-local"
            required
            value={scheduleDt}
            onChange={(e) => setScheduleDt(e.target.value)}
            className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-semibold"
          />
          <div className="flex justify-end gap-2">
            <button
              type="button"
              onClick={() => setScheduleOpen(false)}
              className="rounded-xl border border-slate-300 px-4 py-2 text-xs font-semibold"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={working}
              className="rounded-xl bg-[#1267CC] px-5 py-2 text-xs font-bold text-white"
            >
              Xác nhận hẹn giờ
            </button>
          </div>
        </form>
      </Modal>
      </div>
    </>
  );
}

/* ============================================================================
 * 2. API KEYS, APP SECRETS & ACCESS TOKEN CONFIGURATION CENTER ("#/social/config")
 * ========================================================================== */
interface ProviderConfigResponse {
  general: {
    social_media_public_base_url: string;
    api_public_base_url: string;
    oauth_redirect_allowlist: string;
    r2_storage: {
      endpoint_url: string;
      bucket_name: string;
      has_access_key_id: boolean;
      access_key_id_hint: string;
      has_secret_access_key: boolean;
      secret_access_key_hint: string;
      credentials_configured: boolean;
      sdk_available: boolean;
      configured: boolean;
    };
    callbacks: {
      zalo_oa: string;
      facebook_page: string;
      tiktok: string;
      tiktok_webhook: string;
    };
  };
  zalo_oa: {
    app_id: string;
    has_app_secret: boolean;
    app_secret_hint: string;
    configured: boolean;
  };
  facebook_page: {
    app_id: string;
    has_app_secret: boolean;
    app_secret_hint: string;
    delete_api_approved: boolean;
    configured: boolean;
  };
  tiktok: {
    env_mode?: "sandbox" | "production";
    client_key: string;
    has_client_secret: boolean;
    client_secret_hint: string;
    prod_client_key?: string;
    has_prod_client_secret?: boolean;
    prod_client_secret_hint?: string;
    sandbox_client_key?: string;
    has_sandbox_client_secret?: boolean;
    sandbox_client_secret_hint?: string;
    has_webhook_secret: boolean;
    webhook_secret_hint: string;
    oauth_scopes: string;
    audit_approved: boolean;
    verified_media_prefixes: string;
    configured: boolean;
  };
}

export function SocialApiConfigView({
  accounts,
  onRefreshAll,
}: {
  accounts: SocialAccount[];
  onRefreshAll: () => Promise<void>;
}) {
  const { toast, confirmAction } = useApp();
  const { health, checkingHealth, refreshHealth } = useSocialHealthCheck();
  const [loading, setLoading] = useState(true);
  const [savingCfg, setSavingCfg] = useState(false);
  const [cfgData, setCfgData] = useState<ProviderConfigResponse | null>(null);

  // Editable provider config form
  const [form, setForm] = useState({
    oauth_redirect_allowlist: "",
    zalo_app_id: "",
    zalo_app_secret: "",
    meta_app_id: "",
    meta_app_secret: "",
    meta_delete_api_approved: false,
    tiktok_env_mode: "sandbox" as "sandbox" | "production",
    tiktok_client_key: "",
    tiktok_client_secret: "",
    tiktok_prod_client_key: "",
    tiktok_prod_client_secret: "",
    tiktok_sandbox_client_key: "",
    tiktok_sandbox_client_secret: "",
    tiktok_webhook_secret: "",
    tiktok_oauth_scopes: "user.info.basic,video.publish,video.upload",
    tiktok_audit_approved: false,
    tiktok_verified_media_prefixes: "",
    r2_endpoint_url: "",
    r2_bucket_name: "",
    r2_access_key_id: "",
    r2_secret_access_key: "",
  });

  // Direct Access Token connection form
  const [tokPlat, setTokPlat] = useState<"zalo_oa" | "facebook_page" | "tiktok">("zalo_oa");
  const [tokAccess, setTokAccess] = useState("");
  const [tokRefresh, setTokRefresh] = useState("");
  const [tokExtId, setTokExtId] = useState("");
  const [tokName, setTokName] = useState("");
  const [tokVerifyOnline, setTokVerifyOnline] = useState(true);
  const [savingToken, setSavingToken] = useState(false);

  const loadConfig = useCallback(async () => {
    setLoading(true);
    try {
      const res = await apiFetch<ProviderConfigResponse>(
        "/api/admin/social/provider-config"
      );
      setCfgData(res);
      setForm({
        oauth_redirect_allowlist: res.general.oauth_redirect_allowlist || "",
        zalo_app_id: res.zalo_oa.app_id || "",
        zalo_app_secret: "",
        meta_app_id: res.facebook_page.app_id || "",
        meta_app_secret: "",
        meta_delete_api_approved: Boolean(res.facebook_page.delete_api_approved),
        tiktok_env_mode:
          res.tiktok.env_mode === "sandbox" ? "sandbox" : "production",
        tiktok_client_key: res.tiktok.client_key || "",
        tiktok_client_secret: "",
        tiktok_prod_client_key:
          res.tiktok.prod_client_key ||
          (res.tiktok.env_mode !== "sandbox" ? res.tiktok.client_key || "" : ""),
        tiktok_prod_client_secret: "",
        tiktok_sandbox_client_key:
          res.tiktok.sandbox_client_key ||
          (res.tiktok.env_mode === "sandbox" ? res.tiktok.client_key || "" : ""),
        tiktok_sandbox_client_secret: "",
        tiktok_webhook_secret: "",
        tiktok_oauth_scopes:
          res.tiktok.oauth_scopes || "user.info.basic,video.publish,video.upload",
        tiktok_audit_approved: Boolean(res.tiktok.audit_approved),
        tiktok_verified_media_prefixes: res.tiktok.verified_media_prefixes || "",
        r2_endpoint_url: res.general.r2_storage.endpoint_url || "",
        r2_bucket_name: res.general.r2_storage.bucket_name || "",
        r2_access_key_id: "",
        r2_secret_access_key: "",
      });
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tải được cấu hình API");
    } finally {
      setLoading(false);
    }
  }, [toast]);

  useEffect(() => {
    void loadConfig();
  }, [loadConfig]);

  const handleSaveProviderConfig = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavingCfg(true);
    try {
      const res = await apiFetch<ProviderConfigResponse>(
        "/api/admin/social/provider-config",
        {
          method: "PUT",
          json: {
            oauth_redirect_allowlist: form.oauth_redirect_allowlist.trim(),
            zalo_app_id: form.zalo_app_id.trim(),
            ...(form.zalo_app_secret.trim()
              ? { zalo_app_secret: form.zalo_app_secret.trim() }
              : {}),
            meta_app_id: form.meta_app_id.trim(),
            ...(form.meta_app_secret.trim()
              ? { meta_app_secret: form.meta_app_secret.trim() }
              : {}),
            meta_delete_api_approved: form.meta_delete_api_approved,
            tiktok_env_mode: form.tiktok_env_mode,
            tiktok_prod_client_key: form.tiktok_prod_client_key.trim(),
            ...(form.tiktok_prod_client_secret.trim()
              ? { tiktok_prod_client_secret: form.tiktok_prod_client_secret.trim() }
              : {}),
            tiktok_sandbox_client_key: form.tiktok_sandbox_client_key.trim(),
            ...(form.tiktok_sandbox_client_secret.trim()
              ? {
                  tiktok_sandbox_client_secret:
                    form.tiktok_sandbox_client_secret.trim(),
                }
              : {}),
            tiktok_client_key:
              form.tiktok_env_mode === "sandbox"
                ? form.tiktok_sandbox_client_key.trim()
                : form.tiktok_prod_client_key.trim(),
            ...(form.tiktok_webhook_secret.trim()
              ? { tiktok_webhook_secret: form.tiktok_webhook_secret.trim() }
              : {}),
            tiktok_oauth_scopes: form.tiktok_oauth_scopes.trim(),
            tiktok_audit_approved: form.tiktok_audit_approved,
            tiktok_verified_media_prefixes: form.tiktok_verified_media_prefixes.trim(),
            r2_endpoint_url: form.r2_endpoint_url.trim(),
            r2_bucket_name: form.r2_bucket_name.trim(),
            ...(form.r2_access_key_id.trim()
              ? { r2_access_key_id: form.r2_access_key_id.trim() }
              : {}),
            ...(form.r2_secret_access_key.trim()
              ? { r2_secret_access_key: form.r2_secret_access_key.trim() }
              : {}),
          },
        }
      );
      setCfgData(res);
      setForm((p) => ({
        ...p,
        zalo_app_secret: "",
        meta_app_secret: "",
        tiktok_client_secret: "",
        tiktok_prod_client_secret: "",
        tiktok_sandbox_client_secret: "",
        tiktok_webhook_secret: "",
        r2_access_key_id: "",
        r2_secret_access_key: "",
      }));
      toast.success("Đã mã hóa và lưu cấu hình social / R2 thành công!");
      await onRefreshAll();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu cấu hình thất bại");
    } finally {
      setSavingCfg(false);
    }
  };

  const handleStartOAuth = async (plat: string) => {
    try {
      const res = await apiFetch<{ authorization_url: string }>(
        `/api/admin/social/oauth/${plat}/start`,
        { method: "POST", json: {} }
      );
      window.open(res.authorization_url, "_blank", "noopener,noreferrer");
      toast.info("Đã mở trang đăng nhập ủy quyền OAuth trong tab mới");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể khởi tạo OAuth");
    }
  };

  const handleSaveManualToken = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!tokAccess.trim()) {
      toast.error("Vui lòng dán Access Token vào ô");
      return;
    }
    setSavingToken(true);
    try {
      const saved = await apiFetch<SocialAccount>(
        "/api/admin/social/accounts/manual-token",
        {
          method: "POST",
          json: {
            platform: tokPlat,
            access_token: tokAccess.trim(),
            refresh_token: tokRefresh.trim() || null,
            external_account_id: tokExtId.trim() || null,
            display_name: tokName.trim() || null,
            verify_online: tokVerifyOnline,
          },
        }
      );
      toast.success(`Đã mã hóa & kết nối kênh "${saved.display_name}" thành công!`);
      setTokAccess("");
      setTokRefresh("");
      setTokExtId("");
      setTokName("");
      await onRefreshAll();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Lưu Access Token thất bại");
    } finally {
      setSavingToken(false);
    }
  };

  const handleDisconnect = async (acc: SocialAccount) => {
    const ok = await confirmAction({
      title: `Xóa Token & Ngắt kết nối "${acc.display_name}"`,
      description: "Ciphertext token trong cơ sở dữ liệu sẽ bị xóa ngay lập tức.",
      confirmLabel: "Ngắt kết nối",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/admin/social/accounts/${acc.id}`, { method: "DELETE" });
      toast.success("Đã xóa token & ngắt kết nối kênh");
      await onRefreshAll();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Ngắt kết nối thất bại");
    }
  };

  const handleRefreshTokenCaps = async (id: number) => {
    try {
      await apiFetch(`/api/admin/social/accounts/${id}/refresh-capabilities`, {
        method: "POST",
      });
      toast.success("Đã kiểm tra & làm mới quyền token");
      await onRefreshAll();
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Kiểm tra token thất bại");
    }
  };

  if (loading) {
    return (
      <div className="py-16 flex justify-center">
        <Loader2 className="w-7 h-7 animate-spin text-[#1267CC]" />
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <SocialHealthAlertBanner
        health={health}
        checking={checkingHealth}
        onRefresh={() => void refreshHealth(true)}
      />
      {/* SECTION A: DIRECT ACCESS TOKEN PASTE + CONNECTED ACCOUNTS */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Direct Access Token Form */}
        <form
          onSubmit={handleSaveManualToken}
          className="lg:col-span-6 rounded-2xl border border-sky-100 bg-white p-6 shadow-xs space-y-4 text-xs"
        >
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
              <KeyRound className="w-4 h-4 text-[#0284C7]" />
              Nhập trực tiếp Access Token
            </h2>
          </div>

          <div>
            <label className="block font-bold text-slate-700 mb-1">Chọn nền tảng</label>
            <select
              value={tokPlat}
              onChange={(e) =>
                setTokPlat(e.target.value as "zalo_oa" | "facebook_page" | "tiktok")
              }
              className="w-full rounded-xl border border-slate-300 px-3 py-2 font-bold text-slate-900"
            >
              <option value="zalo_oa">Zalo Official Account (Zalo OA)</option>
              <option value="facebook_page">Facebook Fanpage (Page Access Token)</option>
              <option value="tiktok">TikTok (Creator Access Token)</option>
            </select>
          </div>

          <div>
            <label className="block font-bold text-slate-700 mb-1">
              Access Token <span className="text-rose-600">*</span>
            </label>
            <textarea
              rows={3}
              required
              value={tokAccess}
              onChange={(e) => setTokAccess(e.target.value)}
              placeholder="Dán chuỗi Access Token chính thức từ Zalo OA / Meta Graph / TikTok Developer..."
              className="w-full rounded-xl border border-slate-300 p-2.5 font-mono"
            />
          </div>

          {tokPlat !== "facebook_page" && (
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Refresh Token (Khuyên nhập cho Zalo OA / TikTok để tự động gia hạn)
              </label>
              <input
                type="password"
                value={tokRefresh}
                onChange={(e) => setTokRefresh(e.target.value)}
                placeholder="Dán Refresh Token (tùy chọn)..."
                className="w-full rounded-xl border border-slate-300 px-3 py-2 font-mono"
              />
            </div>
          )}

          <div className="flex items-center justify-between rounded-xl bg-slate-50 border border-slate-200 px-3.5 py-2.5">
            <p className="font-bold text-slate-800">
              Xác thực Token trực tuyến với nền tảng
            </p>
            <Switch checked={tokVerifyOnline} onChange={setTokVerifyOnline} />
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 items-end">
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                ID Kênh (OA / Page / Open ID){" "}
                {!tokVerifyOnline && <span className="text-rose-600">*</span>}
              </label>
              <input
                type="text"
                required={!tokVerifyOnline}
                value={tokExtId}
                onChange={(e) => setTokExtId(e.target.value)}
                placeholder={tokVerifyOnline ? "Tự động điền khi xác thực" : "Nhập ID kênh..."}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 font-mono"
              />
            </div>
            <div>
              <label className="block font-bold text-slate-700 mb-1">
                Tên hiển thị Kênh {!tokVerifyOnline && <span className="text-rose-600">*</span>}
              </label>
              <input
                type="text"
                required={!tokVerifyOnline}
                value={tokName}
                onChange={(e) => setTokName(e.target.value)}
                placeholder={tokVerifyOnline ? "Tự động điền khi xác thực" : "VD: TITKUL Fanpage"}
                className="w-full rounded-xl border border-slate-300 px-3 py-2"
              />
            </div>
          </div>

          <div className="flex justify-end pt-1">
            <button
              type="submit"
              disabled={savingToken}
              className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-5 py-2.5 font-extrabold text-white shadow-xs hover:bg-blue-700 disabled:opacity-50"
            >
              {savingToken ? (
                <Loader2 className="w-4 h-4 animate-spin" />
              ) : (
                <Plus className="w-4 h-4" />
              )}
              Mã hóa & Kết nối Token Kênh
            </button>
          </div>
        </form>

        {/* Connected Accounts Table */}
        <div className="lg:col-span-6 rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-4">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-base font-extrabold text-slate-900">
              Các Kênh Đã Kết Nối ({accounts.length})
            </h2>
            <button
              type="button"
              onClick={() => void onRefreshAll()}
              className="rounded-xl border border-slate-200 p-2 text-slate-600 hover:bg-slate-50"
            >
              <RefreshCw className="w-4 h-4" />
            </button>
          </div>

          {accounts.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-slate-50 p-8 text-center text-xs text-slate-500">
              Chưa có kênh OAuth nào được gắn Token.
              <br />
              Bạn có thể <strong>dán Access Token ở khung bên trái</strong> hoặc cấu hình App ID bên dưới để <strong>đăng nhập OAuth tự động</strong>.
            </div>
          ) : (
            <div className="space-y-3">
              {accounts.map((acc) => (
                <div
                  key={acc.id}
                  className="rounded-xl border border-slate-200 p-3.5 flex flex-wrap items-center justify-between gap-3 text-xs"
                >
                  <div className="space-y-1">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <Badge tone="blue">
                        {acc.platform === "zalo_oa"
                          ? "Zalo OA"
                          : acc.platform === "facebook_page"
                          ? "Facebook Fanpage"
                          : "TikTok"}
                      </Badge>
                      <strong className="text-sm text-slate-900">{acc.display_name}</strong>
                      <Badge tone={acc.status === "connected" ? "green" : "red"}>
                        {acc.status === "connected" ? "Đang hoạt động" : "Cần cấp lại Token"}
                      </Badge>
                    </div>
                    <p className="text-slate-500 font-mono text-[11px]">
                      ID: {acc.external_account_id} • AccessToken:{" "}
                      {acc.has_access_token ? "✓ Đã mã hóa" : "Không"} • RefreshToken:{" "}
                      {acc.has_refresh_token ? "✓ Có" : "Không"}
                    </p>
                  </div>

                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => void handleRefreshTokenCaps(acc.id)}
                      className="inline-flex items-center gap-1 rounded-lg border border-slate-300 px-2.5 py-1.5 font-semibold text-slate-700 hover:bg-slate-50"
                    >
                      <RefreshCw className="w-3.5 h-3.5" /> Kiểm tra
                    </button>
                    <button
                      type="button"
                      onClick={() => void handleDisconnect(acc)}
                      className="inline-flex items-center gap-1 rounded-lg border border-rose-200 bg-rose-50 px-2.5 py-1.5 font-bold text-rose-700 hover:bg-rose-100"
                    >
                      <Ban className="w-3.5 h-3.5" /> Xóa
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* SECTION B: DEVELOPER APP ID / CLIENT SECRET / OAUTH & MEDIA DOMAIN CONFIG */}
      <form
        onSubmit={handleSaveProviderConfig}
        className="rounded-2xl border border-slate-200 bg-white p-6 shadow-xs space-y-6 text-xs"
      >
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-100 pb-4">
          <h2 className="text-base font-extrabold text-slate-900 flex items-center gap-2">
            <Settings2 className="w-4 h-4 text-[#0284C7]" />
            Cấu hình Ứng dụng Developer (App ID, Secret & OAuth)
          </h2>
          <button
            type="submit"
            disabled={savingCfg}
            className="inline-flex items-center gap-2 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-5 py-2.5 text-xs sm:text-sm font-extrabold text-white shadow-sm hover:from-[#0369A1] hover:to-[#0284C7] disabled:opacity-50"
          >
            {savingCfg ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Save className="w-4 h-4" />
            )}
            Lưu toàn bộ Cấu hình App & R2
          </button>
        </div>

        {/* 3 App Cards */}
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-5">
          {/* 1. ZALO OA APP */}
          <div className="rounded-2xl border border-slate-200 bg-slate-50/60 p-4 space-y-3 flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <PlatformBrandLogo platform="zalo_oa" size={34} />
                  <h3 className="text-sm font-extrabold text-slate-900">1. Zalo OA App</h3>
                </div>
                <Badge tone={cfgData?.zalo_oa.configured ? "green" : "amber"}>
                  {cfgData?.zalo_oa.configured ? "Đã đủ khóa" : "Chưa điền"}
                </Badge>
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Zalo App ID</label>
                <input
                  type="text"
                  value={form.zalo_app_id}
                  onChange={(e) => setForm((p) => ({ ...p, zalo_app_id: e.target.value }))}
                  placeholder="Nhập App ID Zalo Developer..."
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  Zalo App Secret{" "}
                  {cfgData?.zalo_oa.app_secret_hint
                    ? `(Đã lưu: ${cfgData.zalo_oa.app_secret_hint})`
                    : ""}
                </label>
                <input
                  type="password"
                  value={form.zalo_app_secret}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, zalo_app_secret: e.target.value }))
                  }
                  placeholder="Để trống nếu giữ nguyên"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-500 mb-1">
                  Callback URL khai báo trên Zalo Portal:
                </label>
                <div className="flex items-center gap-1">
                  <input
                    type="text"
                    readOnly
                    value={cfgData?.general.callbacks.zalo_oa || ""}
                    className="flex-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-mono text-slate-600"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard.writeText(
                        cfgData?.general.callbacks.zalo_oa || ""
                      );
                      toast.success("Đã sao chép Zalo Callback URL");
                    }}
                    className="rounded-lg border border-slate-300 bg-white p-1.5"
                  >
                    <Copy className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>

            <button
              type="button"
              disabled={!cfgData?.zalo_oa.configured}
              onClick={() => void handleStartOAuth("zalo_oa")}
              className="w-full rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] py-2 font-bold text-white hover:from-[#0369A1] hover:to-[#0284C7] disabled:opacity-40"
            >
              Kết nối OAuth Zalo OA
            </button>
          </div>

          {/* 2. FACEBOOK FANPAGE APP */}
          <div className="rounded-2xl border border-slate-200 bg-slate-50/60 p-4 space-y-3 flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <PlatformBrandLogo platform="facebook_page" size={34} />
                  <h3 className="text-sm font-extrabold text-slate-900">
                    2. Facebook App
                  </h3>
                </div>
                <Badge tone={cfgData?.facebook_page.configured ? "green" : "amber"}>
                  {cfgData?.facebook_page.configured ? "Đã đủ khóa" : "Chưa điền"}
                </Badge>
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">Meta App ID</label>
                <input
                  type="text"
                  value={form.meta_app_id}
                  onChange={(e) => setForm((p) => ({ ...p, meta_app_id: e.target.value }))}
                  placeholder="Nhập Meta App ID..."
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  Meta App Secret{" "}
                  {cfgData?.facebook_page.app_secret_hint
                    ? `(Đã lưu: ${cfgData.facebook_page.app_secret_hint})`
                    : ""}
                </label>
                <input
                  type="password"
                  value={form.meta_app_secret}
                  onChange={(e) =>
                    setForm((p) => ({ ...p, meta_app_secret: e.target.value }))
                  }
                  placeholder="Để trống nếu giữ nguyên"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                />
              </div>
              <div className="flex items-center justify-between pt-1">
                <span className="font-semibold text-slate-700">
                  App được Meta cấp quyền xóa bài API
                </span>
                <Switch
                  checked={form.meta_delete_api_approved}
                  onChange={(n) =>
                    setForm((p) => ({ ...p, meta_delete_api_approved: n }))
                  }
                />
              </div>
              <div>
                <label className="block font-bold text-slate-500 mb-1">
                  OAuth Redirect URI trên Meta Portal:
                </label>
                <div className="flex items-center gap-1">
                  <input
                    type="text"
                    readOnly
                    value={cfgData?.general.callbacks.facebook_page || ""}
                    className="flex-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-mono text-slate-600"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard.writeText(
                        cfgData?.general.callbacks.facebook_page || ""
                      );
                      toast.success("Đã sao chép Facebook Callback URL");
                    }}
                    className="rounded-lg border border-slate-300 bg-white p-1.5"
                  >
                    <Copy className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>

            <button
              type="button"
              disabled={!cfgData?.facebook_page.configured}
              onClick={() => void handleStartOAuth("facebook_page")}
              className="w-full rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] py-2 font-bold text-white hover:from-[#0369A1] hover:to-[#0284C7] disabled:opacity-40"
            >
              Kết nối OAuth Fanpage
            </button>
          </div>

          {/* 3. TIKTOK APP */}
          <div className="rounded-2xl border border-slate-200 bg-slate-50/60 p-4 space-y-3 flex flex-col justify-between">
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2.5">
                  <PlatformBrandLogo platform="tiktok" size={34} />
                  <h3 className="text-sm font-extrabold text-slate-900">
                    3. TikTok App
                  </h3>
                </div>
                <Badge tone={cfgData?.tiktok.configured ? "green" : "amber"}>
                  {cfgData?.tiktok.configured
                    ? form.tiktok_env_mode === "sandbox"
                      ? "Đang bật Sandbox"
                      : "Đang bật Production"
                    : "Chưa điền"}
                </Badge>
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  Môi trường TikTok đang kích hoạt
                </label>
                <div className="grid grid-cols-2 gap-1.5 rounded-xl border border-slate-200 bg-white p-1">
                  <button
                    type="button"
                    onClick={() =>
                      setForm((p) => ({ ...p, tiktok_env_mode: "sandbox" }))
                    }
                    className={`rounded-lg py-1.5 text-xs font-extrabold transition ${
                      form.tiktok_env_mode === "sandbox"
                        ? "bg-amber-500 text-white shadow-2xs"
                        : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    Sandbox (Thử nghiệm)
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      setForm((p) => ({ ...p, tiktok_env_mode: "production" }))
                    }
                    className={`rounded-lg py-1.5 text-xs font-extrabold transition ${
                      form.tiktok_env_mode === "production"
                        ? "bg-[#0284C7] text-white shadow-2xs"
                        : "text-slate-600 hover:bg-slate-50"
                    }`}
                  >
                    Production (Chính thức)
                  </button>
                </div>
              </div>
              {form.tiktok_env_mode === "sandbox" ? (
                <>
                  <div>
                    <label className="block font-bold text-slate-700 mb-1">
                      Sandbox Client Key
                    </label>
                    <input
                      type="text"
                      value={form.tiktok_sandbox_client_key}
                      onChange={(e) =>
                        setForm((p) => ({
                          ...p,
                          tiktok_sandbox_client_key: e.target.value,
                        }))
                      }
                      placeholder="sb..."
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                    />
                  </div>
                  <div>
                    <label className="block font-bold text-slate-700 mb-1">
                      Sandbox Client Secret{" "}
                      {cfgData?.tiktok.sandbox_client_secret_hint
                        ? `(Đã lưu: ${cfgData.tiktok.sandbox_client_secret_hint})`
                        : ""}
                    </label>
                    <input
                      type="password"
                      value={form.tiktok_sandbox_client_secret}
                      onChange={(e) =>
                        setForm((p) => ({
                          ...p,
                          tiktok_sandbox_client_secret: e.target.value,
                        }))
                      }
                      placeholder="Để trống nếu giữ nguyên"
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                    />
                  </div>
                </>
              ) : (
                <>
                  <div>
                    <label className="block font-bold text-slate-700 mb-1">
                      Production Client Key
                    </label>
                    <input
                      type="text"
                      value={form.tiktok_prod_client_key}
                      onChange={(e) =>
                        setForm((p) => ({
                          ...p,
                          tiktok_prod_client_key: e.target.value,
                        }))
                      }
                      placeholder="aw..."
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                    />
                  </div>
                  <div>
                    <label className="block font-bold text-slate-700 mb-1">
                      Production Client Secret{" "}
                      {cfgData?.tiktok.prod_client_secret_hint
                        ? `(Đã lưu: ${cfgData.tiktok.prod_client_secret_hint})`
                        : ""}
                    </label>
                    <input
                      type="password"
                      value={form.tiktok_prod_client_secret}
                      onChange={(e) =>
                        setForm((p) => ({
                          ...p,
                          tiktok_prod_client_secret: e.target.value,
                        }))
                      }
                      placeholder="Để trống nếu giữ nguyên"
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                    />
                  </div>
                </>
              )}
              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  Quyền OAuth (Scopes trên TikTok Portal)
                </label>
                <input
                  type="text"
                  value={form.tiktok_oauth_scopes}
                  onChange={(e) =>
                    setForm((p) => ({
                      ...p,
                      tiktok_oauth_scopes: e.target.value,
                    }))
                  }
                  placeholder="user.info.basic,video.publish,video.upload,user.info.stats,video.list"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-[11px] font-mono"
                />
              </div>
              <div>
                <label className="block font-bold text-slate-700 mb-1">
                  Domain Media HTTPS đã xác minh TikTok
                </label>
                <input
                  type="text"
                  value={form.tiktok_verified_media_prefixes}
                  onChange={(e) =>
                    setForm((p) => ({
                      ...p,
                      tiktok_verified_media_prefixes: e.target.value,
                    }))
                  }
                  placeholder="https://titkul.vn/upload/"
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono"
                />
              </div>
              <div className="flex items-center justify-between pt-1">
                <span className="font-semibold text-slate-700">
                  App đã qua TikTok Audit (Cho đăng Public)
                </span>
                <Switch
                  checked={form.tiktok_audit_approved}
                  onChange={(n) => setForm((p) => ({ ...p, tiktok_audit_approved: n }))}
                />
              </div>
              <div>
                <label className="block font-bold text-slate-500 mb-1">
                  Redirect URI trên TikTok Portal:
                </label>
                <div className="flex items-center gap-1">
                  <input
                    type="text"
                    readOnly
                    value={cfgData?.general.callbacks.tiktok || ""}
                    className="flex-1 rounded-lg border border-slate-200 bg-white px-2 py-1 text-[11px] font-mono text-slate-600"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      void navigator.clipboard.writeText(
                        cfgData?.general.callbacks.tiktok || ""
                      );
                      toast.success("Đã sao chép TikTok Callback URL");
                    }}
                    className="rounded-lg border border-slate-300 bg-white p-1.5"
                  >
                    <Copy className="w-3.5 h-3.5" />
                  </button>
                </div>
              </div>
            </div>

            <button
              type="button"
              disabled={!cfgData?.tiktok.configured}
              onClick={() => void handleStartOAuth("tiktok")}
              className="w-full rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] py-2 font-bold text-white hover:from-[#0369A1] hover:to-[#0284C7] disabled:opacity-40"
            >
              Kết nối OAuth TikTok
            </button>
          </div>
        </div>

        <section className="rounded-2xl border border-orange-200 bg-orange-50/50 p-4 space-y-4">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div className="flex items-start gap-3 min-w-0 flex-1">
              <CloudflareLogo size={40} badge="R2" />
              <div className="min-w-0 flex-1">
                <h3 className="text-sm font-extrabold text-slate-900">
                  Cloudflare R2 cho ảnh bài đăng
                </h3>
                <p className="mt-0.5 text-xs leading-relaxed text-slate-600">
                  Sota giữ bản local để quản trị và tự động tải media lên bucket R2 trước khi gửi URL HTTPS cho Zalo OA (tự động dùng Presigned HTTPS URL nếu chưa gắn domain r2.dev riêng).
                </p>
              </div>
            </div>
            <Badge tone={cfgData?.general.r2_storage.configured ? "green" : "amber"}>
              {cfgData?.general.r2_storage.configured
                ? "R2 đã cấu hình"
                : cfgData?.general.r2_storage.credentials_configured && !cfgData.general.r2_storage.sdk_available
                ? "Thiếu SDK boto3"
                : "Chưa bật R2"}
            </Badge>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">R2 S3 API Endpoint</label>
              <input
                type="url"
                value={form.r2_endpoint_url}
                onChange={(e) => setForm((p) => ({ ...p, r2_endpoint_url: e.target.value }))}
                placeholder="https://<account-id>.r2.cloudflarestorage.com"
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono text-xs"
              />
              <p className="mt-1 text-[11px] text-slate-500">Chỉ nhập endpoint tài khoản. Không thêm tên bucket vào cuối.</p>
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">Tên bucket</label>
              <input
                type="text"
                value={form.r2_bucket_name}
                onChange={(e) => setForm((p) => ({ ...p, r2_bucket_name: e.target.value }))}
                placeholder="titkul-social-media"
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                R2 Access Key ID {cfgData?.general.r2_storage.access_key_id_hint ? `(đã lưu ${cfgData.general.r2_storage.access_key_id_hint})` : ""}
              </label>
              <input
                type="password"
                autoComplete="new-password"
                value={form.r2_access_key_id}
                onChange={(e) => setForm((p) => ({ ...p, r2_access_key_id: e.target.value }))}
                placeholder="Để trống nếu giữ khóa đã lưu"
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono text-xs"
              />
            </div>
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                R2 Secret Access Key {cfgData?.general.r2_storage.secret_access_key_hint ? `(đã lưu ${cfgData.general.r2_storage.secret_access_key_hint})` : ""}
              </label>
              <input
                type="password"
                autoComplete="new-password"
                value={form.r2_secret_access_key}
                onChange={(e) => setForm((p) => ({ ...p, r2_secret_access_key: e.target.value }))}
                placeholder="Để trống nếu giữ khóa đã lưu"
                className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 font-mono text-xs"
              />
            </div>
          </div>
          <p className="text-[11px] leading-relaxed text-orange-900">
            Hãy tạo token Object Read &amp; Write giới hạn riêng cho bucket này. Khóa được mã hóa phía Sota và API chỉ trả về trạng thái cùng vài ký tự nhận diện.
            Vì khóa vừa được gửi trong chat, hãy thu hồi khóa đó trên Cloudflare và nhập khóa mới tại đây.
          </p>
          {cfgData?.general.r2_storage.credentials_configured && !cfgData.general.r2_storage.sdk_available && (
            <p className="rounded-xl border border-amber-200 bg-amber-50 px-3 py-2 text-xs font-semibold text-amber-900">
              Sota API chưa có SDK boto3 trong môi trường đang chạy. Cần cài requirements.txt rồi khởi động lại API và worker trước khi tải ảnh lên R2.
            </p>
          )}
        </section>
      </form>
    </div>
  );
}

import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  SocialMediaEditor,
  resolveTargetMediaItems,
  useSocialMedia,
} from "../components/SocialMediaEditor";
import {
  type SocialAttachmentMode,
  SocialVideoSection,
  buildCombinedMediaPayload,
  evaluateVideoChannelsPreflight,
  resolveTargetSplitMedia,
  splitMediaToImagesAndVideo,
  useSocialVideo,
} from "../components/SocialVideoSection";
import { useNavigate } from "react-router-dom";
import { ApiError, apiFetch } from "../lib/api";
import {
  extractSummaryFromBody,
  invalidateSocialDraftCachesForPost,
  ZALO_OA_SUMMARY_REQUIRED_MSG,
  zaloOaHtmlToPlainText,
} from "../lib/socialSummary";
import type {
  SocialAccount,
  SocialMediaRef,
  SocialPost,
  SocialTarget,
} from "../lib/types";
import { useApp } from "../context/AppContext";
import { AuthenticatedImage, Badge, Modal, Switch } from "../components/UiKit";
import { PlatformBrandLogo } from "../components/SocialBrandIcons";
import {
  Search,
  RefreshCw,
  Pencil,
  Trash2,
  ExternalLink,
  CopyPlus,
  QrCode,
  Send,
  RotateCcw,
  Ban,
  CheckCircle2,
  AlertTriangle,
  Clock,
  Layers,
  ListFilter,
  Globe,
  Upload,
  Loader2,
  Eye,
  Film,
  UserCheck,
  ArrowUpRight,
  Save,
} from "lucide-react";

type ChannelKey = "zalo_oa" | "zalo_personal" | "facebook_page" | "tiktok";
type StateGroupFilter =
  | "all"
  | "published"
  | "pending"
  | "draft"
  | "failed"
  | "remote_deleted"
  | "deleted";
type LayoutTab = "by_target" | "by_post" | "remote_live";

interface PublicationsSummary {
  total: number;
  published: number;
  pending: number;
  draft: number;
  failed: number;
  deleted: number;
  remote_deleted?: number;
  by_platform: Record<string, number>;
}

function isTargetRemoteDeleted(t: SocialTarget): boolean {
  return (
    t.last_error_code === "remote_post_deleted" ||
    Boolean(t.remote_deleted_at) ||
    t.last_sync_summary?.outcome === "remote_deleted"
  );
}

interface PublicationsResponse {
  items: SocialTarget[];
  has_more: boolean;
  next_cursor: string | null;
  summary?: PublicationsSummary;
}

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

const PLATFORM_LABELS: Record<ChannelKey, string> = {
  zalo_oa: "Zalo OA",
  zalo_personal: "Zalo cá nhân",
  facebook_page: "Facebook Fanpage",
  tiktok: "TikTok",
};

function stateBadgeTone(state: string): "green" | "blue" | "amber" | "red" | "neutral" {
  switch (state) {
    case "published":
    case "manually_shared":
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
    queued: "Đang chờ đăng",
    publishing: "Đang gửi lên trang",
    published: "Đã đăng lên trang",
    queued_in_inbox: "Đã gửi vào hộp thư TikTok",
    partial: "Đăng một phần",
    manual_share_required: "Chờ quét QR Zalo",
    manually_shared: "Đã chia sẻ Zalo",
    failed: "Đăng thất bại",
    delete_queued: "Đang gỡ bài",
    deleted: "Đã gỡ",
    cancelled: "Đã hủy",
  };
  return map[state] || state;
}

function formatDateTimeVi(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("vi-VN", {
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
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

function extractEffectiveText(target: SocialTarget): {
  title: string;
  description: string;
  body: string;
  hashtagsText: string;
} {
  const opts = target.platform_payload || {};
  // F3 rule: If a field key is explicitly present in `opts` (even as `""` after remote clear),
  // respect the cleared value instead of regenerating from parent post!
  const title =
    "title" in opts && typeof opts.title === "string"
      ? opts.title.trim()
      : (target.post_title || "").trim();
  const description =
    typeof opts.description === "string" ? opts.description : "";

  let body = "";
  if (target.platform === "facebook_page" && "message" in opts && typeof opts.message === "string") {
    body = opts.message.trim();
  } else if (
    (target.platform === "tiktok" || target.platform === "zalo_personal") &&
    "caption" in opts &&
    typeof opts.caption === "string"
  ) {
    body = opts.caption.trim();
  } else if (target.platform === "zalo_oa" && "body_text" in opts && typeof opts.body_text === "string") {
    body = zaloOaHtmlToPlainText(opts.body_text);
  } else {
    body = (target.post_body_text || target.post_body_preview || "").trim();
  }

  const rawTags = Array.isArray(opts.hashtags)
    ? opts.hashtags.filter((t): t is string => typeof t === "string")
    : [];
  return {
    title,
    description,
    body,
    hashtagsText: rawTags.join(" "),
  };
}

export function SocialPublicationsManagerView({
  accounts,
}: {
  accounts: SocialAccount[];
}) {
  const navigate = useNavigate();
  const { toast, confirmAction } = useApp();

  // Filter & layout states
  const [layoutTab, setLayoutTab] = useState<LayoutTab>("by_target");
  const [platformFilter, setPlatformFilter] = useState<"all" | ChannelKey>("all");
  const [stateGroup, setStateGroup] = useState<StateGroupFilter>("all");
  const [accountFilter, setAccountFilter] = useState<number>(0);
  const [searchInput, setSearchInput] = useState("");
  const [debouncedQuery, setDebouncedQuery] = useState("");

  // Loaded data
  const [items, setItems] = useState<SocialTarget[]>([]);
  const [summary, setSummary] = useState<PublicationsSummary>({
    total: 0,
    published: 0,
    pending: 0,
    draft: 0,
    failed: 0,
    deleted: 0,
    remote_deleted: 0,
    by_platform: { zalo_oa: 0, zalo_personal: 0, facebook_page: 0, tiktok: 0 },
  });
  const [hasMore, setHasMore] = useState(false);
  const [nextCursor, setNextCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [loadingMore, setLoadingMore] = useState(false);

  // Live remote posts tab state
  const [liveAccountId, setLiveAccountId] = useState<number>(0);
  const [liveItems, setLiveItems] = useState<Array<Record<string, unknown>>>([]);
  const [loadingLive, setLoadingLive] = useState(false);

  // Single-target Smart Edit Modal
  const [editTarget, setEditTarget] = useState<SocialTarget | null>(null);
  const [editPostDetail, setEditPostDetail] = useState<SocialPost | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editDesc, setEditDesc] = useState("");
  const [editBody, setEditBody] = useState("");
  const [editAuthor, setEditAuthor] = useState("");
  const [editZaloStatus, setEditZaloStatus] = useState<"show" | "hide">("show");
  const [editZaloComment, setEditZaloComment] = useState<"show" | "hide">("show");
  const [editFbLink, setEditFbLink] = useState("");
  const [editFbHashtags, setEditFbHashtags] = useState("");
  const [editFbPublished, setEditFbPublished] = useState(true);
  const [editTiktokPrivacy, setEditTiktokPrivacy] = useState("SELF_ONLY");
  const [editTiktokMode, setEditTiktokMode] = useState<"DIRECT_POST" | "MEDIA_UPLOAD">("MEDIA_UPLOAD");
  const editMediaEditor = useSocialMedia();
  const {
    items: editMedia,
    reset: setEditMedia,
    busy: uploadingEditMedia,
  } = editMediaEditor;
  const editVideoEditor = useSocialVideo();
  const [editAttachmentMode, setEditAttachmentMode] = useState<SocialAttachmentMode>("images");
  const [editBaselineSignature, setEditBaselineSignature] = useState<string>("[]");
  const [editRescheduleDt, setEditRescheduleDt] = useState("");
  const [savingEdit, setSavingEdit] = useState(false);

  // Multi-channel Batch Edit Modal (from "Gom theo bài viết gốc")
  const [batchPost, setBatchPost] = useState<{
    post_id: number;
    title: string;
    body_text: string;
    media: SocialMediaRef[];
    targets: SocialTarget[];
  } | null>(null);
  const [batchTitle, setBatchTitle] = useState("");
  const [batchDesc, setBatchDesc] = useState("");
  const [batchBody, setBatchBody] = useState("");
  const [batchSelectedTargetIds, setBatchSelectedTargetIds] = useState<Record<number, boolean>>({});
  const [savingBatch, setSavingBatch] = useState(false);

  // QR Preview Modal (for Zalo cá nhân quick scan / regenerate)
  const [qrModal, setQrModal] = useState<SharePackageCreated | null>(null);

  // Debounce search box
  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQuery(searchInput.trim());
    }, 280);
    return () => window.clearTimeout(timer);
  }, [searchInput]);

  // Default live account selection
  useEffect(() => {
    const connected = accounts.filter((a) => a.is_active && a.status === "connected");
    if (connected.length > 0 && !connected.some((a) => a.id === liveAccountId)) {
      setLiveAccountId(connected[0].id);
    }
  }, [accounts, liveAccountId]);

  const fetchPublications = useCallback(
    async (cursor?: string | null) => {
      if (cursor) {
        setLoadingMore(true);
      } else {
        setLoading(true);
      }
      try {
        const params = new URLSearchParams();
        params.set("limit", "40");
        if (platformFilter !== "all") params.set("platform", platformFilter);
        if (stateGroup !== "all") params.set("state_group", stateGroup);
        if (accountFilter > 0) params.set("account_id", String(accountFilter));
        if (debouncedQuery) params.set("q", debouncedQuery);
        if (cursor) params.set("cursor", cursor);

        const res = await apiFetch<PublicationsResponse>(
          `/api/admin/social/publications?${params.toString()}`
        );
        if (cursor) {
          setItems((prev) => [...prev, ...(res.items || [])]);
        } else {
          setItems(res.items || []);
        }
        if (res.summary) setSummary(res.summary);
        setHasMore(Boolean(res.has_more));
        setNextCursor(res.next_cursor || null);
      } catch (err) {
        toast.error(
          err instanceof Error ? err.message : "Không tải được danh sách bài đăng mạng xã hội"
        );
      } finally {
        setLoading(false);
        setLoadingMore(false);
      }
    },
    [accountFilter, debouncedQuery, platformFilter, stateGroup, toast]
  );

  useEffect(() => {
    void fetchPublications(null);
  }, [fetchPublications]);

  // Group items by post_id for the Multi-channel grouped view
  const groupedByPost = useMemo(() => {
    const map = new Map<
      number,
      {
        post_id: number;
        title: string;
        body_text: string;
        post_state: string;
        media: SocialMediaRef[];
        updated_at: string | null;
        targets: SocialTarget[];
      }
    >();
    for (const t of items) {
      const existing = map.get(t.post_id);
      if (existing) {
        existing.targets.push(t);
      } else {
        map.set(t.post_id, {
          post_id: t.post_id,
          title: t.post_title || "",
          body_text: t.post_body_text || t.post_body_preview || "",
          post_state: t.post_state || t.state,
          media: t.post_media || [],
          updated_at: t.updated_at,
          targets: [t],
        });
      }
    }
    return Array.from(map.values());
  }, [items]);

  // Fetch live posts from remote platform API
  const handleLoadLiveRemotePosts = useCallback(
    async (accId: number) => {
      if (!accId) return;
      setLoadingLive(true);
      try {
        const res = await apiFetch<{ items?: Array<Record<string, unknown>> }>(
          `/api/admin/social/accounts/${accId}/remote-posts?limit=15`
        );
        setLiveItems(res.items || []);
      } catch (err) {
        setLiveItems([]);
        toast.error(
          err instanceof Error
            ? err.message
            : "Không đọc được danh sách bài trực tiếp từ nền tảng"
        );
      } finally {
        setLoadingLive(false);
      }
    },
    [toast]
  );

  useEffect(() => {
    if (layoutTab === "remote_live" && liveAccountId > 0) {
      void handleLoadLiveRemotePosts(liveAccountId);
    }
  }, [layoutTab, liveAccountId, handleLoadLiveRemotePosts]);

  // Open Smart Edit Modal for a specific channel target
  const openEditModal = async (target: SocialTarget) => {
    const eff = extractEffectiveText(target);
    const opts = target.platform_payload || {};
    setEditTarget(target);
    setEditPostDetail(null);
    setEditTitle(eff.title);
    setEditDesc(eff.description);
    setEditBody(eff.body);
    setEditAuthor(typeof opts.author === "string" ? opts.author : "");
    setEditZaloStatus(opts.status === "hide" ? "hide" : "show");
    setEditZaloComment(opts.comment === "hide" ? "hide" : "show");
    setEditFbLink(typeof opts.link === "string" ? opts.link : "");
    setEditFbHashtags(eff.hashtagsText);
    setEditFbPublished(opts.published !== false);
    setEditTiktokPrivacy(
      typeof opts.privacy_level === "string" && opts.privacy_level
        ? opts.privacy_level
        : "SELF_ONLY"
    );
    setEditTiktokMode(opts.post_mode === "DIRECT_POST" ? "DIRECT_POST" : "MEDIA_UPLOAD");
    const initialSplit = resolveTargetSplitMedia(target, target.post_media || []);
    setEditAttachmentMode(initialSplit.mode);
    setEditMedia(initialSplit.images);
    editVideoEditor.resetVideo(initialSplit.video);
    setEditBaselineSignature(
      JSON.stringify(
        buildCombinedMediaPayload(initialSplit.mode, initialSplit.images, initialSplit.video).map(
          (m) => `${m.bucket}/${m.filename}/${m.role || ""}`
        )
      )
    );
    setEditRescheduleDt("");

    try {
      const fullPost = await apiFetch<SocialPost>(`/api/admin/social/posts/${target.post_id}`);
      setEditPostDetail(fullPost);
      const freshTarget =
        (fullPost.targets || []).find((t) => t.id === target.id) || target;
      const freshSplit = resolveTargetSplitMedia(
        freshTarget,
        fullPost.media || target.post_media || []
      );
      setEditAttachmentMode(freshSplit.mode);
      setEditMedia(freshSplit.images);
      editVideoEditor.resetVideo(freshSplit.video);
      setEditBaselineSignature(
        JSON.stringify(
          buildCombinedMediaPayload(freshSplit.mode, freshSplit.images, freshSplit.video).map(
            (m) => `${m.bucket}/${m.filename}/${m.role || ""}`
          )
        )
      );
    } catch {
      // fallback to target snapshot
    }
  };

  const buildEditedPlatformPayload = (
    plat: ChannelKey,
    values: {
      title: string;
      desc: string;
      body: string;
      author: string;
      zaloStatus: "show" | "hide";
      zaloComment: "show" | "hide";
      fbLink: string;
      fbHashtags: string;
      fbPublished: boolean;
      tiktokPrivacy: string;
      tiktokMode: "DIRECT_POST" | "MEDIA_UPLOAD";
      combinedMediaPayload: Array<{
        bucket: string;
        filename: string;
        caption?: string;
        alt_text?: string;
        role?: "video_cover";
      }>;
      includeTargetMediaOverride?: boolean;
    }
  ): Record<string, unknown> => {
    const cleanBody = values.body.trim();
    const cleanTitle = values.title.trim();
    if (plat === "zalo_personal") {
      return {
        caption: cleanBody,
        media: values.combinedMediaPayload,
      };
    }
    if (plat === "zalo_oa") {
      return {
        title: (cleanTitle || cleanBody.split("\n")[0] || "Thông báo").slice(0, 150),
        description: values.desc.trim().slice(0, 300),
        body_text: cleanBody,
        ...(values.author.trim() ? { author: values.author.trim().slice(0, 50) } : {}),
        status: values.zaloStatus,
        comment: values.zaloComment,
        ...(values.includeTargetMediaOverride
          ? { media: values.combinedMediaPayload }
          : {}),
      };
    }
    if (plat === "facebook_page") {
      const tags = values.fbHashtags
        .split(/[\s,]+/)
        .map((t) => t.trim())
        .filter(Boolean)
        .slice(0, 30);
      return {
        message: cleanBody,
        ...(values.fbLink.trim() ? { link: values.fbLink.trim() } : {}),
        ...(tags.length > 0 ? { hashtags: tags } : {}),
        published: values.fbPublished,
        ...(values.includeTargetMediaOverride
          ? { media: values.combinedMediaPayload }
          : {}),
      };
    }
    return {
      post_mode: values.tiktokMode,
      ...(values.tiktokMode === "DIRECT_POST"
        ? { privacy_level: values.tiktokPrivacy || "SELF_ONLY" }
        : {}),
      title: (cleanTitle || cleanBody.split("\n")[0] || "TITKUL").slice(0, 90),
      caption: cleanBody.slice(0, 2200),
      ...(values.includeTargetMediaOverride
        ? { media: values.combinedMediaPayload }
        : {}),
    };
  };

  const editSubmitLockRef = useRef(false);

  // Determine whether the parent post is locked by any remote OAuth published/in-flight target
  const isParentPostLocked = useMemo(() => {
    const remoteLockedStates = new Set([
      "publishing",
      "published",
      "queued_in_inbox",
      "delete_queued",
    ]);
    if (!editPostDetail) {
      return (
        editTarget?.platform !== "zalo_personal" &&
        Boolean(editTarget && remoteLockedStates.has(editTarget.state))
      );
    }
    return (
      editPostDetail.state === "publishing" ||
      (editPostDetail.targets || []).some(
        (t) => t.platform !== "zalo_personal" && remoteLockedStates.has(t.state)
      )
    );
  }, [editPostDetail, editTarget]);

  const currentEditCombinedMedia = useMemo(
    () =>
      buildCombinedMediaPayload(
        editAttachmentMode,
        editMedia,
        editVideoEditor.video
      ),
    [editAttachmentMode, editMedia, editVideoEditor.video]
  );

  const hasPublishedFacebookMediaChanged = useMemo(() => {
    if (!editTarget || editTarget.platform !== "facebook_page" || editTarget.state !== "published") {
      return false;
    }
    const nowSig = JSON.stringify(
      currentEditCombinedMedia.map((m) => `${m.bucket}/${m.filename}/${m.role || ""}`)
    );
    return nowSig !== editBaselineSignature;
  }, [editTarget, currentEditCombinedMedia, editBaselineSignature]);

  // Action A in Edit Modal: Save / Update existing target (remote API edit OR local draft/scheduled/QR update)
  const handleSaveTargetChanges = async (mode: "save" | "publish_now" | "reschedule" | "regen_qr") => {
    if (!editTarget || editSubmitLockRef.current) return;
    if (uploadingEditMedia || editVideoEditor.busy) {
      toast.error("Vui lòng chờ lượt tải ảnh/video hoàn tất trước khi lưu.");
      return;
    }
    if (!editBody.trim()) {
      toast.error("Nội dung bài viết không được để trống.");
      return;
    }
    if (
      editAttachmentMode === "video" &&
      !editVideoEditor.video &&
      (mode === "publish_now" || mode === "reschedule" || mode === "regen_qr" || editTarget.state === "published")
    ) {
      toast.error(
        "Bạn đang chọn mục Video đính kèm nhưng chưa tải tệp video lên. Hãy chọn tệp video hoặc chuyển sang mục Hình ảnh."
      );
      return;
    }
    if (hasPublishedFacebookMediaChanged) {
      toast.error(
        "Meta Graph API không cho phép sửa ảnh/video của bài Facebook Fanpage đã đăng. Hãy chọn 'Nhân bản thành bài nháp mới' / 'Nhân bản & Đăng bản mới', hoặc khôi phục lại media cũ để chỉ sửa chữ."
      );
      return;
    }
    if (editTarget.platform === "zalo_oa" && editTarget.state === "published") {
      const baseItems: Array<string> = (() => {
        try {
          const parsed = JSON.parse(editBaselineSignature) as string[];
          return parsed.filter((s) => /\.(mp4|mov|webm)\//i.test(s));
        } catch {
          return [];
        }
      })();
      const nextItems = currentEditCombinedMedia
        .filter((m) => /\.(mp4|mov|webm)$/i.test(m.filename))
        .map((m) => `${m.bucket}/${m.filename}/${m.role || ""}`);
      if (JSON.stringify(baseItems) !== JSON.stringify(nextItems)) {
        toast.error(
          "Zalo OA không hỗ trợ thay đổi tệp video gốc hoặc đổi qua lại giữa bài Ảnh và bài Video trên bài đã xuất bản. Hãy dùng 'Nhân bản thành bài mới' ở cột dưới."
        );
        return;
      }
    }
    if (
      editAttachmentMode === "video" &&
      editVideoEditor.video &&
      (mode === "publish_now" || mode === "reschedule" || mode === "regen_qr" || editTarget.state === "published")
    ) {
      const preflight = evaluateVideoChannelsPreflight(editVideoEditor.video, [
        editTarget.platform,
      ]);
      const blocked = preflight.find((p) => !p.supported);
      if (blocked) {
        toast.error(`${blocked.label}: ${blocked.reason}`);
        return;
      }
    }
    if (
      editTarget.platform === "zalo_oa" &&
      (editTarget.state === "published" ||
        mode === "publish_now" ||
        mode === "reschedule")
    ) {
      if (!editDesc.trim()) {
        toast.error(ZALO_OA_SUMMARY_REQUIRED_MSG);
        return;
      }
      if (currentEditCombinedMedia.length === 0) {
        toast.error("Bài viết Zalo OA bắt buộc đính kèm ít nhất 1 Ảnh bìa (hoặc Video kèm Ảnh bìa 16:9).");
        return;
      }
    }
    if (
      editTarget.platform === "tiktok" &&
      (mode === "publish_now" || mode === "reschedule") &&
      currentEditCombinedMedia.length === 0
    ) {
      toast.error("Kênh TikTok bắt buộc đính kèm Video hoặc Hình ảnh trước khi đăng hoặc hẹn giờ.");
      return;
    }

    editSubmitLockRef.current = true;
    setSavingEdit(true);
    try {
      const plat = editTarget.platform;
      const builtPayload = buildEditedPlatformPayload(plat, {
        title: editTitle,
        desc: editDesc,
        body: editBody,
        author: editAuthor,
        zaloStatus: editZaloStatus,
        zaloComment: editZaloComment,
        fbLink: editFbLink,
        fbHashtags: editFbHashtags,
        fbPublished: editFbPublished,
        tiktokPrivacy: editTiktokPrivacy,
        tiktokMode: editTiktokMode,
        combinedMediaPayload: currentEditCombinedMedia,
        includeTargetMediaOverride:
          (plat === "zalo_oa" && editTarget.state === "published") ||
          (editTarget.state !== "published" && isParentPostLocked),
      });

      // 1. Live remote edit for an already-published OAuth target
      if (editTarget.state === "published" && plat !== "zalo_personal") {
        const res = await apiFetch<{ job_id: number }>(
          `/api/admin/social/targets/${editTarget.id}/edit`,
          {
            method: "POST",
            json: {
              confirmed: true,
              platform_payload: builtPayload,
              ...(editTarget.target_version
                ? { expected_target_version: editTarget.target_version }
                : {}),
            },
          }
        );
        invalidateSocialDraftCachesForPost(editTarget.post_id, "dispatched");
        toast.success(
          `Đã gửi lệnh cập nhật bài đã đăng trên ${PLATFORM_LABELS[plat]} (Job #${res.job_id})`
        );
        setEditTarget(null);
        await fetchPublications(null);
        return;
      }

      // 2. If target is currently queued (scheduled), cancel its pending job first so it unlocks to draft
      if (editTarget.state === "queued" && editTarget.active_job?.state === "queued") {
        await apiFetch(`/api/admin/social/jobs/${editTarget.active_job.job_id}/cancel`, {
          method: "POST",
        });
      }

      // 3. If parent post is locked by another remote OAuth target and user edits Zalo cá nhân,
      //    update the Zalo cá nhân target payload directly in place!
      if (!isParentPostLocked) {
        await apiFetch(`/api/admin/social/posts/${editTarget.post_id}`, {
          method: "PATCH",
          json: {
            title: editTitle.trim() || null,
            body_text: editBody.trim(),
            media: currentEditCombinedMedia,
          },
        });
      }

      // 4. Update target platform payload (with optimistic version check against concurrent sync!)
      await apiFetch(`/api/admin/social/targets/${editTarget.id}`, {
        method: "PATCH",
        json: {
          platform_payload: builtPayload,
          ...(editTarget.target_version
            ? { expected_target_version: editTarget.target_version }
            : {}),
        },
      });

      if (mode === "regen_qr" && plat === "zalo_personal") {
        const pkg = await apiFetch<SharePackageCreated>(
          `/api/admin/social/targets/${editTarget.id}/share-package`,
          {
            method: "POST",
            json: { ttl_hours: 72, allow_mobile_confirm: true },
          }
        );
        toast.success("Đã lưu thay đổi & tạo Mã QR mới!");
        setEditTarget(null);
        setQrModal(pkg);
      } else if (mode === "publish_now" && plat !== "zalo_personal") {
        const res = await apiFetch<{ job_id: number }>(
          `/api/admin/social/targets/${editTarget.id}/publish`,
          { method: "POST", json: { confirmed: true } }
        );
        invalidateSocialDraftCachesForPost(editTarget.post_id, "dispatched");
        toast.success(`Đã lưu thay đổi & xếp hàng đăng ngay (Job #${res.job_id})`);
        setEditTarget(null);
      } else if (mode === "reschedule" && plat !== "zalo_personal") {
        if (!editRescheduleDt) {
          toast.error("Vui lòng chọn thời điểm hẹn giờ mới.");
          setSavingEdit(false);
          return;
        }
        await apiFetch(`/api/admin/social/posts/${editTarget.post_id}/schedule`, {
          method: "POST",
          json: {
            scheduled_at: toLocalIsoWithOffset(editRescheduleDt),
            confirmed: true,
            target_ids: [editTarget.id],
          },
        });
        invalidateSocialDraftCachesForPost(editTarget.post_id, "updated");
        toast.success("Đã lưu thay đổi & đặt lịch hẹn giờ mới!");
        setEditTarget(null);
      } else {
        invalidateSocialDraftCachesForPost(editTarget.post_id, "updated");
        toast.success("Đã lưu thay đổi bài viết thành công!");
        setEditTarget(null);
      }

      if (mode === "regen_qr") {
        invalidateSocialDraftCachesForPost(editTarget.post_id, "updated");
      }

      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể cập nhật bài viết");
    } finally {
      editSubmitLockRef.current = false;
      setSavingEdit(false);
    }
  };

  // Action B in Edit Modal: Clone edited content + new media as a brand-new publication & optionally publish immediately
  const handleCloneAsNewPost = async (publishImmediately: boolean) => {
    if (!editTarget || editSubmitLockRef.current) return;
    if (uploadingEditMedia || editVideoEditor.busy) {
      toast.error("Vui lòng chờ lượt tải ảnh/video hoàn tất trước khi nhân bản.");
      return;
    }
    if (!editBody.trim()) {
      toast.error("Nội dung bài viết không được để trống.");
      return;
    }
    if (publishImmediately && editAttachmentMode === "video" && !editVideoEditor.video) {
      toast.error(
        "Bạn đang chọn mục Video đính kèm nhưng chưa tải tệp video lên. Hãy chọn tệp video hoặc chuyển sang mục Hình ảnh."
      );
      return;
    }
    if (
      publishImmediately &&
      editAttachmentMode === "video" &&
      editVideoEditor.video
    ) {
      const preflight = evaluateVideoChannelsPreflight(editVideoEditor.video, [
        editTarget.platform,
      ]);
      const blocked = preflight.find((p) => !p.supported);
      if (blocked) {
        toast.error(`${blocked.label}: ${blocked.reason}`);
        return;
      }
    }
    if (publishImmediately && editTarget.platform === "zalo_oa") {
      if (!editDesc.trim()) {
        toast.error(ZALO_OA_SUMMARY_REQUIRED_MSG);
        return;
      }
      if (currentEditCombinedMedia.length === 0) {
        toast.error("Bài viết Zalo OA bắt buộc đính kèm ít nhất 1 Ảnh bìa (hoặc Video kèm Ảnh bìa 16:9).");
        return;
      }
    }
    editSubmitLockRef.current = true;
    setSavingEdit(true);
    try {
      const plat = editTarget.platform;
      const builtPayload = buildEditedPlatformPayload(plat, {
        title: editTitle,
        desc: editDesc,
        body: editBody,
        author: editAuthor,
        zaloStatus: editZaloStatus,
        zaloComment: editZaloComment,
        fbLink: editFbLink,
        fbHashtags: editFbHashtags,
        fbPublished: editFbPublished,
        tiktokPrivacy: editTiktokPrivacy,
        tiktokMode: editTiktokMode,
        combinedMediaPayload: currentEditCombinedMedia,
        includeTargetMediaOverride: false,
      });

      const createdPost = await apiFetch<SocialPost>("/api/admin/social/posts", {
        method: "POST",
        json: {
          title: editTitle.trim() || null,
          body_text: editBody.trim(),
          media: currentEditCombinedMedia,
          state: publishImmediately ? "ready" : "draft",
        },
      });

      const createdTarget = await apiFetch<SocialTarget>(
        `/api/admin/social/posts/${createdPost.id}/targets`,
        {
          method: "POST",
          json: {
            platform: plat,
            social_account_id: plat === "zalo_personal" ? 0 : editTarget.social_account_id,
            platform_payload: builtPayload,
          },
        }
      );

      if (plat === "zalo_personal" && publishImmediately) {
        const pkg = await apiFetch<SharePackageCreated>(
          `/api/admin/social/targets/${createdTarget.id}/share-package`,
          {
            method: "POST",
            json: { ttl_hours: 72, allow_mobile_confirm: true },
          }
        );
        toast.success(`Đã tạo bản mới #${createdPost.id} kèm Mã QR sẵn sàng quét!`);
        setEditTarget(null);
        setQrModal(pkg);
      } else if (publishImmediately && plat !== "zalo_personal") {
        const res = await apiFetch<{ job_id: number }>(
          `/api/admin/social/targets/${createdTarget.id}/publish`,
          { method: "POST", json: { confirmed: true } }
        );
        toast.success(
          `Đã tạo bản mới #${createdPost.id} và xếp hàng đăng lên ${PLATFORM_LABELS[plat]} (Job #${res.job_id})`
        );
        setEditTarget(null);
      } else {
        toast.success(`Đã nhân bản thành bài nháp mới #${createdPost.id}`);
        setEditTarget(null);
      }

      invalidateSocialDraftCachesForPost(
        createdPost.id,
        publishImmediately && plat !== "zalo_personal" ? "dispatched" : "updated"
      );
      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể nhân bản bài viết");
    } finally {
      editSubmitLockRef.current = false;
      setSavingEdit(false);
    }
  };

  // Open Multi-Channel Batch Edit Modal
  const openBatchEditModal = (group: {
    post_id: number;
    title: string;
    body_text: string;
    media: SocialMediaRef[];
    targets: SocialTarget[];
  }) => {
    setBatchPost(group);
    setBatchTitle(group.title || "");
    const zoaTarget = group.targets.find((t) => t.platform === "zalo_oa");
    const savedZoaDesc =
      typeof zoaTarget?.platform_payload?.description === "string"
        ? zoaTarget.platform_payload.description
        : "";
    setBatchDesc(savedZoaDesc);
    setBatchBody(group.body_text || "");
    const sel: Record<number, boolean> = {};
    for (const t of group.targets) {
      if (t.state !== "deleted" && t.state !== "delete_queued") {
        sel[t.id] = true;
      }
    }
    setBatchSelectedTargetIds(sel);
  };

  // Execute Multi-Channel Batch Update across all checked targets of a post
  const handleSaveBatchAcrossChannels = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!batchPost || !batchBody.trim()) return;
    const chosenTargets = batchPost.targets.filter((t) => batchSelectedTargetIds[t.id]);
    if (chosenTargets.length === 0) {
      toast.error("Hãy tích chọn ít nhất 1 trang/kênh cần áp dụng thay đổi.");
      return;
    }
    if (
      chosenTargets.some(
        (t) => t.platform === "zalo_oa" && t.state === "published"
      ) &&
      !batchDesc.trim()
    ) {
      toast.error(ZALO_OA_SUMMARY_REQUIRED_MSG);
      return;
    }

    setSavingBatch(true);
    try {
      const fullPost = await apiFetch<SocialPost>(`/api/admin/social/posts/${batchPost.post_id}`);
      const remoteLockedStates = new Set([
        "publishing",
        "published",
        "queued_in_inbox",
        "delete_queued",
      ]);

      // Cancel queued schedule jobs on chosen targets first if any are queued
      for (const t of chosenTargets) {
        if (t.state === "queued" && t.active_job?.state === "queued") {
          await apiFetch(`/api/admin/social/jobs/${t.active_job.job_id}/cancel`, {
            method: "POST",
          });
        }
      }

      const refreshedPost = await apiFetch<SocialPost>(
        `/api/admin/social/posts/${batchPost.post_id}`
      );
      const postLocked =
        refreshedPost.state === "publishing" ||
        (refreshedPost.targets || []).some(
          (t) => t.platform !== "zalo_personal" && remoteLockedStates.has(t.state)
        );

      if (!postLocked) {
        await apiFetch(`/api/admin/social/posts/${batchPost.post_id}`, {
          method: "PATCH",
          json: {
            title: batchTitle.trim() || null,
            body_text: batchBody.trim(),
          },
        });
      }

      const splitFull = splitMediaToImagesAndVideo(fullPost.media || []);
      const mediaRefs = buildCombinedMediaPayload(
        splitFull.mode,
        splitFull.images,
        splitFull.video
      );

      let okCount = 0;
      const notes: string[] = [];

      for (const t of chosenTargets) {
        const plat = t.platform;
        const oldOpts = t.platform_payload || {};
        const payload = buildEditedPlatformPayload(plat, {
          title: batchTitle,
          desc: batchDesc,
          body: batchBody,
          author: typeof oldOpts.author === "string" ? oldOpts.author : "",
          zaloStatus: oldOpts.status === "hide" ? "hide" : "show",
          zaloComment: oldOpts.comment === "hide" ? "hide" : "show",
          fbLink: typeof oldOpts.link === "string" ? oldOpts.link : "",
          fbHashtags: Array.isArray(oldOpts.hashtags) ? oldOpts.hashtags.join(" ") : "",
          fbPublished: oldOpts.published !== false,
          tiktokPrivacy:
            typeof oldOpts.privacy_level === "string" ? oldOpts.privacy_level : "SELF_ONLY",
          tiktokMode: oldOpts.post_mode === "DIRECT_POST" ? "DIRECT_POST" : "MEDIA_UPLOAD",
          combinedMediaPayload: mediaRefs,
        });

        try {
          if (t.state === "published" && plat !== "zalo_personal") {
            const res = await apiFetch<{ job_id: number }>(
              `/api/admin/social/targets/${t.id}/edit`,
              {
                method: "POST",
                json: { confirmed: true, platform_payload: payload },
              }
            );
            okCount += 1;
            notes.push(`${PLATFORM_LABELS[plat]}: đã gửi cập nhật API (Job #${res.job_id})`);
          } else if (
            t.state === "draft" ||
            t.state === "failed" ||
            t.state === "queued" ||
            t.state === "manual_share_required" ||
            t.state === "manually_shared"
          ) {
            await apiFetch(`/api/admin/social/targets/${t.id}`, {
              method: "PATCH",
              json: { platform_payload: payload },
            });
            okCount += 1;
            notes.push(`${PLATFORM_LABELS[plat]}: đã cập nhật nội dung`);
          } else {
            notes.push(
              `${PLATFORM_LABELS[plat]}: trạng thái '${stateLabelVi(
                t.state
              )}' cần nhân bản bài mới nếu muốn đăng lại`
            );
          }
        } catch (subErr) {
          notes.push(
            `${PLATFORM_LABELS[plat]}: ${
              subErr instanceof Error ? subErr.message : "Không cập nhật được qua API"
            }`
          );
        }
      }

      if (okCount > 0) {
        toast.success(`Đã cập nhật ${okCount}/${chosenTargets.length} kênh (${notes.join(" • ")})`);
      } else {
        toast.info(notes.join(" • "));
      }
      invalidateSocialDraftCachesForPost(batchPost.post_id, "updated");
      setBatchPost(null);
      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Cập nhật đồng loạt thất bại");
    } finally {
      setSavingBatch(false);
    }
  };

  // Row quick actions
  const handleQuickGenerateQr = async (target: SocialTarget) => {
    try {
      const pkg = await apiFetch<SharePackageCreated>(
        `/api/admin/social/targets/${target.id}/share-package`,
        {
          method: "POST",
          json: { ttl_hours: 72, allow_mobile_confirm: true },
        }
      );
      setQrModal(pkg);
      toast.success("Đã mở Mã QR chia sẻ Zalo cá nhân!");
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không tạo được Mã QR");
    }
  };

  const handleMarkZaloShared = async (target: SocialTarget) => {
    try {
      await apiFetch(`/api/admin/social/targets/${target.id}/mark-manually-shared`, {
        method: "POST",
        json: { confirmed: true },
      });
      invalidateSocialDraftCachesForPost(target.post_id, "updated");
      toast.success("Đã xác nhận bài viết đã đăng lên Zalo cá nhân!");
      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xác nhận được trạng thái");
    }
  };

  const handleSyncRemoteStatus = async (target: SocialTarget) => {
    if (editTarget && editTarget.id === target.id) {
      const ok = await confirmAction({
        title: "Cảnh báo có khung sửa bài đang mở",
        description:
          "Bạn đang mở khung chỉnh sửa bài viết này. Nếu đồng bộ ngay bây giờ, dữ liệu mới nhất từ nền tảng từ xa sẽ là nguồn chính và thay thế bản đang mở. Tiếp tục đồng bộ?",
        confirmLabel: "Đồng bộ từ nền tảng",
        danger: true,
      });
      if (!ok) return;
      setEditTarget(null);
    }

    try {
      const res = await apiFetch<{
        target: SocialTarget;
        sync_summary?: {
          outcome: "updated" | "unchanged" | "remote_deleted";
          changed_fields: string[];
          unverified_fields: string[];
        };
      }>(`/api/admin/social/targets/${target.id}/sync-status`, {
        method: "POST",
        json: target.target_version
          ? { expected_target_version: target.target_version }
          : {},
      });
      invalidateSocialDraftCachesForPost(target.post_id, "updated");
      const summary = res.sync_summary;
      const platName = PLATFORM_LABELS[target.platform];
      if (summary?.outcome === "remote_deleted") {
        await fetchPublications(null);
        const wantPurge = await confirmAction({
          title: `Bài đăng #${target.post_id} không còn trên ${platName}`,
          description: `Đồng bộ xác nhận bài đăng trên "${
            target.account_display_name || platName
          }" đã bị xóa trực tiếp trên mạng xã hội.\n\nBạn có muốn xóa hẳn bản ghi bài viết này khỏi Sota ngay bây giờ không?\n(Nếu bấm Hủy, bài sẽ nằm trong bộ lọc "Không còn trên MXH" để bạn kiểm tra hoặc xóa sau).`,
          confirmLabel: "Xóa khỏi Sota ngay",
          danger: true,
        });
        if (wantPurge) {
          try {
            await apiFetch(`/api/admin/social/targets/${target.id}?force_local=true`, {
              method: "DELETE",
            });
            invalidateSocialDraftCachesForPost(target.post_id, "deleted");
            toast.success(`Đã xóa bản ghi bài đăng #${target.post_id} (${platName}) khỏi Sota.`);
            await fetchPublications(null);
          } catch (delErr) {
            toast.error(
              delErr instanceof Error ? delErr.message : "Không thể xóa bản ghi khỏi Sota"
            );
          }
        } else {
          toast.info(
            `${platName}: Bài không còn trên trang — đã chuyển vào bộ lọc "Không còn trên MXH".`
          );
        }
        return;
      } else if (summary?.outcome === "updated" && summary.changed_fields.length > 0) {
        const unv =
          summary.unverified_fields?.length > 0
            ? ` (Giữ cục bộ phần chưa xác định: ${summary.unverified_fields.join(", ")})`
            : "";
        toast.success(
          `Đã đồng bộ thay đổi từ ${platName}: cập nhật [${summary.changed_fields.join(", ")}]${unv}`
        );
      } else {
        const unv =
          summary?.unverified_fields && summary.unverified_fields.length > 0
            ? ` • Chưa đối chiếu: ${summary.unverified_fields.join(", ")}`
            : "";
        toast.success(`Đã đồng bộ ${platName}: nội dung khớp bản mới nhất trên trang${unv}`);
      }
      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Đồng bộ từ xa thất bại");
    }
  };

  const handleRetryFailed = async (target: SocialTarget) => {
    try {
      const res = await apiFetch<{ job_id: number }>(
        `/api/admin/social/targets/${target.id}/retry`,
        {
          method: "POST",
          json: {
            confirmed: true,
            ...(target.target_version
              ? { expected_target_version: target.target_version }
              : {}),
          },
        }
      );
      invalidateSocialDraftCachesForPost(target.post_id, "dispatched");
      toast.success(`Đã xếp hàng thử đăng lại (Job #${res.job_id})`);
      await fetchPublications(null);
    } catch (err) {
      if (err instanceof ApiError && err.code === "publish_outcome_uncertain_sync_first") {
        const forceOk = await confirmAction({
          title: "Cần đối soát trước khi gửi lại để tránh trùng bài",
          description:
            "Lượt gửi trước bị ngắt kết nối sau khi đã đẩy dữ liệu lên nền tảng nên hệ thống chưa rõ bài đã tạo hay chưa. Bạn nên nhấn 'Đồng bộ' trước. Nếu bạn đã tự kiểm tra trên trang ngoài và chắc chắn bài chưa được tạo, nhấn 'Vẫn gửi lại' để tiếp tục.",
          confirmLabel: "Vẫn gửi lại",
          danger: true,
        });
        if (forceOk) {
          try {
            const forcedRes = await apiFetch<{ job_id: number }>(
              `/api/admin/social/targets/${target.id}/retry`,
              {
                method: "POST",
                json: {
                  confirmed: true,
                  force_republish: true,
                  ...(target.target_version
                    ? { expected_target_version: target.target_version }
                    : {}),
                },
              }
            );
            invalidateSocialDraftCachesForPost(target.post_id, "dispatched");
            toast.success(`Đã xếp hàng gửi lại theo xác nhận thủ công (Job #${forcedRes.job_id})`);
            await fetchPublications(null);
          } catch (fErr) {
            toast.error(fErr instanceof Error ? fErr.message : "Không thể thử lại");
          }
        }
        return;
      }
      toast.error(err instanceof Error ? err.message : "Không thể thử lại");
    }
  };

  const handlePublishDraftTarget = async (target: SocialTarget) => {
    try {
      const res = await apiFetch<{ job_id: number }>(
        `/api/admin/social/targets/${target.id}/publish`,
        { method: "POST", json: { confirmed: true } }
      );
      invalidateSocialDraftCachesForPost(target.post_id, "dispatched");
      toast.success(
        `Đã xếp hàng đăng lên ${
          target.account_display_name || PLATFORM_LABELS[target.platform]
        } (Job #${res.job_id})`
      );
      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không thể đăng bài");
    }
  };

  const handleCancelQueuedJob = async (target: SocialTarget) => {
    if (!target.active_job) return;
    const ok = await confirmAction({
      title: `Hủy lịch hẹn / hàng đợi #${target.active_job.job_id}`,
      description: "Bài viết sẽ được chuyển về bản nháp để bạn tùy ý chỉnh sửa.",
      confirmLabel: "Hủy hàng đợi",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/admin/social/jobs/${target.active_job.job_id}/cancel`, {
        method: "POST",
      });
      invalidateSocialDraftCachesForPost(target.post_id, "updated");
      toast.success("Đã hủy lịch hẹn / tác vụ chờ đăng");
      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không hủy được tác vụ");
    }
  };

  const handlePurgeLocalTarget = async (target: SocialTarget) => {
    const label = PLATFORM_LABELS[target.platform];
    const ok = await confirmAction({
      title: `Xóa hẳn bản ghi bài #${target.post_id} (${label}) khỏi Sota`,
      description: isTargetRemoteDeleted(target)
        ? `Bài đăng này đã không còn tồn tại trên ${label}. Xác nhận xóa hẳn bản ghi khỏi danh sách Sota?`
        : `Bản ghi kênh ${label} của bài #${target.post_id} đã ở trạng thái Đã gỡ. Xác nhận xóa hẳn khỏi Sota?`,
      confirmLabel: "Xóa khỏi Sota",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/admin/social/targets/${target.id}?force_local=true`, {
        method: "DELETE",
      });
      invalidateSocialDraftCachesForPost(target.post_id, "deleted");
      toast.success(`Đã xóa bản ghi bài #${target.post_id} (${label}) khỏi Sota`);
      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xóa được bản ghi khỏi Sota");
    }
  };

  const handlePurgeAllRemoteDeleted = async () => {
    const remoteDeletedTargets = items.filter((t) => isTargetRemoteDeleted(t) || t.state === "deleted");
    if (remoteDeletedTargets.length === 0) return;
    const ok = await confirmAction({
      title: `Xóa tất cả ${remoteDeletedTargets.length} bài không còn trên MXH`,
      description: `Hệ thống sẽ dọn sạch toàn bộ ${remoteDeletedTargets.length} bản ghi bài đăng đã bị xóa trên mạng xã hội khỏi danh sách Sota.`,
      confirmLabel: `Xóa tất cả (${remoteDeletedTargets.length})`,
      danger: true,
    });
    if (!ok) return;
    let deletedCount = 0;
    for (const t of remoteDeletedTargets) {
      try {
        await apiFetch(`/api/admin/social/targets/${t.id}?force_local=true`, {
          method: "DELETE",
        });
        invalidateSocialDraftCachesForPost(t.post_id, "deleted");
        deletedCount += 1;
      } catch {
        // continue purging remaining records
      }
    }
    toast.success(`Đã xóa ${deletedCount}/${remoteDeletedTargets.length} bản ghi khỏi Sota`);
    await fetchPublications(null);
  };

  const handleDeleteOrRemoveTarget = async (target: SocialTarget) => {
    if (target.state === "deleted") {
      await handlePurgeLocalTarget(target);
      return;
    }
    const label = PLATFORM_LABELS[target.platform];
    if (target.state === "published" && target.platform !== "zalo_personal") {
      const ok = await confirmAction({
        title: `Gỡ bài đã đăng trên ${target.account_display_name || label}`,
        description: target.can_remote_delete
          ? "Hệ thống sẽ gửi lệnh API chính thức để gỡ bài viết khỏi trang (hoặc dọn sạch khỏi Sota nếu bài đã bị xóa trên trang từ trước)."
          : `Nền tảng ${label} yêu cầu gỡ thủ công trên ứng dụng/trang quản trị. Bạn muốn kiểm tra lệnh gỡ hoặc xóa bản ghi cục bộ (nếu đã gỡ ngoài trang)?`,
        confirmLabel: target.can_remote_delete ? "Gỡ bài & Xóa" : "Tiếp tục",
        danger: true,
      });
      if (!ok) return;

      try {
        const res = await apiFetch<{ job_id: number; already_deleted?: boolean }>(
          `/api/admin/social/targets/${target.id}/delete`,
          { method: "POST", json: { confirmed: true } }
        );
        let finalJobState = res.already_deleted ? "succeeded" : "queued";
        let jobErrCode = "";
        let jobErrMsg = "";
        if (res.job_id > 0) {
          for (let i = 0; i < 10; i += 1) {
            await new Promise((r) => window.setTimeout(r, 650));
            const jobInfo = await apiFetch<{
              state: string;
              last_error_code?: string | null;
              last_error_message?: string | null;
            }>(`/api/admin/social/jobs/${res.job_id}`);
            finalJobState = jobInfo.state;
            jobErrCode = jobInfo.last_error_code || "";
            jobErrMsg = jobInfo.last_error_message || "";
            if (!["queued", "running"].includes(jobInfo.state)) break;
          }
        }

        if (finalJobState === "succeeded") {
          await apiFetch(`/api/admin/social/targets/${target.id}?force_local=true`, {
            method: "DELETE",
          }).catch(() => {});
          invalidateSocialDraftCachesForPost(target.post_id, "deleted");
          toast.success(`Đã gỡ bài trên ${label} và xóa khỏi danh sách Sota!`);
          await fetchPublications(null);
          return;
        }

        if (finalJobState === "failed") {
          await fetchPublications(null);
          const forceOk = await confirmAction({
            title: `Không gỡ tự động được trên ${label}`,
            description: `${
              jobErrMsg || `Lệnh xóa API trả mã ${jobErrCode || "manual_required"}.`
            }\n\nNếu bạn ĐÃ tự xóa bài này trực tiếp trên ${label} và muốn xóa hẳn bản ghi #${
              target.post_id
            } khỏi Sota, hãy nhấn "Đã xóa trên MXH — Xóa khỏi Sota".`,
            confirmLabel: "Đã xóa trên MXH — Xóa khỏi Sota",
            danger: true,
          });
          if (forceOk) {
            await apiFetch(`/api/admin/social/targets/${target.id}?force_local=true`, {
              method: "DELETE",
            });
            invalidateSocialDraftCachesForPost(target.post_id, "deleted");
            toast.success("Đã xóa bản ghi bài viết khỏi Sota");
            await fetchPublications(null);
          }
          return;
        }

        invalidateSocialDraftCachesForPost(target.post_id, "deleted");
        toast.success(`Đã xếp hàng gỡ bài trên ${label} (Job #${res.job_id})`);
        await fetchPublications(null);
      } catch (err) {
        if (err instanceof ApiError && (err.code === "manual_required" || err.code === "unsupported")) {
          const forceOk = await confirmAction({
            title: `${label} yêu cầu gỡ thủ công trên nền tảng`,
            description: `${err.message}\n\nNếu bạn ĐÃ tự xóa bài trên ${label} và muốn dọn bài viết #${target.post_id} khỏi danh sách quản lý cục bộ, bấm "Đã gỡ ngoài trang — Xóa cục bộ".`,
            confirmLabel: "Đã gỡ ngoài trang — Xóa cục bộ",
            danger: true,
          });
          if (forceOk) {
            try {
              await apiFetch(
                `/api/admin/social/targets/${target.id}?force_local=true`,
                { method: "DELETE" }
              );
              invalidateSocialDraftCachesForPost(target.post_id, "deleted");
              toast.success("Đã dọn bản ghi bài viết khỏi danh sách quản lý");
              await fetchPublications(null);
            } catch (delErr) {
              toast.error(
                delErr instanceof Error ? delErr.message : "Không thể dọn bản ghi cục bộ"
              );
            }
          }
        } else {
          toast.error(err instanceof Error ? err.message : "Không thể gỡ bài");
        }
      }
      return;
    }

    const ok = await confirmAction({
      title: `Xóa bài viết #${target.post_id}`,
      description:
        "Bài viết sẽ được xóa khỏi danh sách quản lý, đồng thời hủy lịch hẹn và thu hồi mã QR chưa dùng.",
      confirmLabel: "Xóa bài viết",
      danger: true,
    });
    if (!ok) return;
    try {
      await apiFetch(`/api/admin/social/posts/${target.post_id}?force_local=true`, {
        method: "DELETE",
      });
      invalidateSocialDraftCachesForPost(target.post_id, "deleted");
      toast.success(`Đã xóa bài viết #${target.post_id}`);
      await fetchPublications(null);
    } catch (err) {
      toast.error(err instanceof Error ? err.message : "Không xóa được bài viết");
    }
  };

  return (
    <div className="space-y-5">
      {/* 1. KPI Summary Strip */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5">
        <button
          type="button"
          onClick={() => setStateGroup("all")}
          className={`text-left rounded-2xl border p-4 transition bg-white ${
            stateGroup === "all"
              ? "border-[#0284C7] ring-2 ring-[#0EA5E9]/20 shadow-xs"
              : "border-sky-100 hover:border-sky-300"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-slate-600">Tất cả bài viết</span>
            <Layers className="w-4 h-4 text-[#0284C7]" />
          </div>
          <p className="text-2xl font-black text-slate-900 mt-1">{summary.total}</p>
        </button>

        <button
          type="button"
          onClick={() => setStateGroup("published")}
          className={`text-left rounded-2xl border p-4 transition bg-white ${
            stateGroup === "published"
              ? "border-emerald-500 ring-2 ring-emerald-500/20 shadow-xs"
              : "border-sky-100 hover:border-sky-300"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-emerald-700">Đã đăng</span>
            <CheckCircle2 className="w-4 h-4 text-emerald-600" />
          </div>
          <p className="text-2xl font-black text-emerald-700 mt-1">{summary.published}</p>
        </button>

        <button
          type="button"
          onClick={() => setStateGroup("pending")}
          className={`text-left rounded-2xl border p-4 transition bg-white ${
            stateGroup === "pending"
              ? "border-sky-500 ring-2 ring-sky-500/20 shadow-xs"
              : "border-sky-100 hover:border-sky-300"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-sky-700">Chờ đăng / QR</span>
            <Clock className="w-4 h-4 text-sky-600" />
          </div>
          <p className="text-2xl font-black text-sky-700 mt-1">{summary.pending}</p>
        </button>

        <button
          type="button"
          onClick={() => setStateGroup("failed")}
          className={`text-left rounded-2xl border p-4 transition bg-white ${
            stateGroup === "failed"
              ? "border-rose-500 ring-2 ring-rose-500/20 shadow-xs"
              : "border-sky-100 hover:border-sky-300"
          }`}
        >
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold text-rose-700">Đăng lỗi</span>
            <AlertTriangle className="w-4 h-4 text-rose-600" />
          </div>
          <p className="text-2xl font-black text-rose-700 mt-1">{summary.failed}</p>
        </button>
      </div>

      {/* 2. View Switcher + Platform Brand Filters + Search Bar */}
      <div className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          {/* Layout switcher */}
          <div className="inline-flex flex-wrap items-center gap-1 rounded-xl bg-slate-100 p-1">
            <button
              type="button"
              onClick={() => setLayoutTab("by_target")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-extrabold transition ${
                layoutTab === "by_target"
                  ? "bg-white text-slate-900 shadow-2xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <ListFilter className="w-3.5 h-3.5 text-[#1267CC]" />
              Theo từng trang đăng ({items.length})
            </button>
            <button
              type="button"
              onClick={() => setLayoutTab("by_post")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-extrabold transition ${
                layoutTab === "by_post"
                  ? "bg-white text-slate-900 shadow-2xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Layers className="w-3.5 h-3.5 text-indigo-600" />
              Gom theo bài viết đa kênh ({groupedByPost.length})
            </button>
            <button
              type="button"
              onClick={() => setLayoutTab("remote_live")}
              className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-extrabold transition ${
                layoutTab === "remote_live"
                  ? "bg-white text-slate-900 shadow-2xs"
                  : "text-slate-600 hover:text-slate-900"
              }`}
            >
              <Globe className="w-3.5 h-3.5 text-emerald-600" />
              Bài trực tiếp trên Trang ngoài (Live API)
            </button>
          </div>

          <button
            type="button"
            onClick={() =>
              layoutTab === "remote_live"
                ? void handleLoadLiveRemotePosts(liveAccountId)
                : void fetchPublications(null)
            }
            className="inline-flex items-center gap-1.5 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-700 hover:bg-slate-100"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading || loadingLive ? "animate-spin" : ""}`} />
            Làm mới danh sách
          </button>
        </div>

        {layoutTab !== "remote_live" && (
          <>
            {/* Platform filter pills with Brand SVG Logos */}
            <div className="flex flex-wrap items-center gap-2">
              <button
                type="button"
                onClick={() => {
                  setPlatformFilter("all");
                  setAccountFilter(0);
                }}
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                  platformFilter === "all"
                    ? "border-[#0284C7] bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] text-white shadow-xs"
                    : "border-slate-200 bg-white text-slate-700 hover:bg-sky-50"
                }`}
              >
                Tất cả 4 kênh ({summary.total})
              </button>

              {(["zalo_oa", "zalo_personal", "facebook_page", "tiktok"] as ChannelKey[]).map(
                (pKey) => {
                  const active = platformFilter === pKey;
                  return (
                    <button
                      key={pKey}
                      type="button"
                      onClick={() => {
                        setPlatformFilter(pKey);
                        setAccountFilter(0);
                      }}
                      className={`inline-flex items-center gap-2 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                        active
                          ? "border-[#1267CC] bg-blue-50/80 text-[#071B43] ring-1 ring-[#1267CC]/25"
                          : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                      }`}
                    >
                      <PlatformBrandLogo platform={pKey} size={20} />
                      <span>{PLATFORM_LABELS[pKey]}</span>
                      <span className="rounded-full bg-slate-100 px-1.5 py-0.5 text-[10px] font-extrabold text-slate-600">
                        {summary.by_platform[pKey] || 0}
                      </span>
                    </button>
                  );
                }
              )}

              <button
                type="button"
                onClick={() =>
                  setStateGroup((prev) =>
                    prev === "remote_deleted" ? "all" : "remote_deleted"
                  )
                }
                className={`inline-flex items-center gap-1.5 rounded-xl border px-3 py-1.5 text-xs font-bold transition ${
                  stateGroup === "remote_deleted"
                    ? "border-rose-500 bg-rose-600 text-white shadow-xs"
                    : (summary.remote_deleted || 0) > 0
                    ? "border-rose-300 bg-rose-50 text-rose-800 hover:bg-rose-100"
                    : "border-slate-200 bg-white text-slate-600 hover:bg-slate-50"
                }`}
                title="Lọc các bài viết khi đồng bộ phát hiện đã không còn tồn tại trên mạng xã hội"
              >
                <AlertTriangle className="w-3.5 h-3.5" />
                <span>Không còn trên MXH</span>
                <span
                  className={`rounded-full px-1.5 py-0.5 text-[10px] font-extrabold ${
                    stateGroup === "remote_deleted"
                      ? "bg-white/20 text-white"
                      : (summary.remote_deleted || 0) > 0
                      ? "bg-rose-200 text-rose-900"
                      : "bg-slate-100 text-slate-600"
                  }`}
                >
                  {summary.remote_deleted || 0}
                </span>
              </button>
            </div>

            {/* Secondary filters: State group, Connected page/account, Search input */}
            <div className="grid grid-cols-1 md:grid-cols-12 gap-2.5 pt-1">
              <div className="md:col-span-5 relative">
                <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                <input
                  type="text"
                  value={searchInput}
                  onChange={(e) => setSearchInput(e.target.value)}
                  placeholder="Tìm theo tiêu đề, nội dung bài viết, tên Fanpage/OA hoặc mã bài..."
                  className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-xs focus:border-[#1267CC] focus:outline-none"
                />
              </div>

              <div className="md:col-span-4">
                <select
                  value={stateGroup}
                  onChange={(e) => setStateGroup(e.target.value as StateGroupFilter)}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 focus:border-[#1267CC] focus:outline-none"
                >
                  <option value="all">Trạng thái: Tất cả ({summary.total})</option>
                  <option value="published">Đã đăng / Đã chia sẻ ({summary.published})</option>
                  <option value="pending">Đang hẹn giờ / Chờ quét QR ({summary.pending})</option>
                  <option value="draft">Bản nháp chưa đăng ({summary.draft})</option>
                  <option value="failed">Đăng lỗi cần sửa ({summary.failed})</option>
                  <option value="remote_deleted">
                    Không còn trên MXH ({summary.remote_deleted || 0})
                  </option>
                  <option value="deleted">Đã gỡ ({summary.deleted})</option>
                </select>
              </div>

              <div className="md:col-span-3">
                <select
                  value={accountFilter}
                  onChange={(e) => setAccountFilter(Number(e.target.value))}
                  className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 focus:border-[#1267CC] focus:outline-none"
                >
                  <option value={0}>Trang đích: Tất cả tài khoản</option>
                  {accounts
                    .filter((a) => platformFilter === "all" || a.platform === platformFilter)
                    .map((acc) => (
                      <option key={acc.id} value={acc.id}>
                        [{PLATFORM_LABELS[acc.platform]}] {acc.display_name}
                      </option>
                    ))}
                </select>
              </div>
            </div>
          </>
        )}
      </div>

      {/* 3A. VIEW 1: BY CHANNEL TARGET (Detailed list across all pages) */}
      {layoutTab === "by_target" && (
        <div className="space-y-3">
          {stateGroup === "remote_deleted" && items.length > 0 && (
            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50/90 px-4 py-3">
              <div className="flex items-start gap-2.5 text-xs text-rose-900">
                <AlertTriangle className="w-4 h-4 text-rose-600 shrink-0 mt-0.5" />
                <div>
                  <p className="font-extrabold">
                    Có {items.length} bài đăng đã không còn tồn tại trên mạng xã hội
                  </p>
                  <p className="text-[11px] text-rose-700 mt-0.5">
                    Các bài này đã bị xóa trực tiếp trên Facebook / Zalo OA / TikTok khi đồng bộ. Bạn
                    có thể xóa từng bản ghi hoặc dọn sạch toàn bộ khỏi Sota.
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={() => void handlePurgeAllRemoteDeleted()}
                className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-rose-600 px-3.5 py-2 text-xs font-extrabold text-white hover:bg-rose-700 shrink-0"
              >
                <Trash2 className="w-3.5 h-3.5" />
                Xóa tất cả khỏi Sota ({items.length})
              </button>
            </div>
          )}

          {loading ? (
            <div className="rounded-2xl border border-slate-200 bg-white p-12 text-center">
              <Loader2 className="w-7 h-7 animate-spin text-[#1267CC] mx-auto mb-2" />
              <p className="text-xs font-semibold text-slate-500">
                Đang tải danh sách bài viết trên tất cả các trang...
              </p>
            </div>
          ) : items.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-12 text-center space-y-3">
              <p className="text-sm font-bold text-slate-700">
                Chưa có bài đăng nào khớp với bộ lọc hiện tại
              </p>
              <p className="text-xs text-slate-500 max-w-md mx-auto">
                Các bài viết được tạo từ mục <strong>Đăng bài chung (Đa kênh)</strong> hoặc từng mục{" "}
                <strong>Zalo OA, Zalo cá nhân, Facebook Fanpage, TikTok</strong> đều tự động tập hợp
                tại đây để bạn quản lý và chỉnh sửa.
              </p>
              <button
                type="button"
                onClick={() => navigate("/social/multi")}
                className="inline-flex items-center gap-2 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-bold text-white hover:bg-[#0E54A8]"
              >
                Soạn bài đăng mới ngay
              </button>
            </div>
          ) : (
            items.map((t) => {
              const eff = extractEffectiveText(t);
              const mediaList = resolveTargetMediaItems(t, t.post_media || []);
              const firstMedia = mediaList[0];

              return (
                <div
                  key={t.id}
                  className="rounded-2xl border border-slate-200 bg-white p-4 shadow-2xs hover:border-slate-300 transition"
                >
                  <div className="flex flex-col lg:flex-row lg:items-start gap-4">
                    {/* Media preview thumbnail */}
                    <div className="relative h-22 w-28 shrink-0 rounded-xl overflow-hidden border border-slate-200 bg-slate-50 flex items-center justify-center">
                      {firstMedia ? (
                        firstMedia.media_kind === "video" ? (
                          <div className="flex flex-col items-center justify-center text-slate-500">
                            <Film className="w-6 h-6 mb-1" />
                            <span className="text-[10px] font-bold">VIDEO</span>
                          </div>
                        ) : (
                          <AuthenticatedImage
                            bucket={firstMedia.bucket}
                            filename={firstMedia.filename}
                            spec="240x200x1"
                            className="w-full h-full object-cover"
                          />
                        )
                      ) : (
                        <span className="text-[11px] font-semibold text-slate-400">Văn bản</span>
                      )}
                      {mediaList.length > 1 && (
                        <span className="absolute bottom-1.5 right-1.5 rounded-md bg-slate-900/80 px-1.5 py-0.5 text-[10px] font-bold text-white">
                          +{mediaList.length - 1} tệp
                        </span>
                      )}
                    </div>

                    {/* Main post & channel metadata */}
                    <div className="flex-1 min-w-0 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <PlatformBrandLogo platform={t.platform} size={24} />
                        <span className="text-xs font-extrabold text-slate-900">
                          {t.platform === "zalo_personal"
                            ? "Zalo cá nhân (Gói QR Di động)"
                            : t.account_display_name || PLATFORM_LABELS[t.platform]}
                        </span>
                        <Badge tone={stateBadgeTone(t.state)}>{stateLabelVi(t.state)}</Badge>
                        {isTargetRemoteDeleted(t) && (
                          <Badge tone="red">Không còn trên MXH</Badge>
                        )}
                        {t.platform === "zalo_oa" && t.state === "published" && (
                          <Badge
                            tone={
                              String(t.platform_payload?.status || "show") === "hide"
                                ? "amber"
                                : "green"
                            }
                          >
                            {String(t.platform_payload?.status || "show") === "hide"
                              ? "Đang ẩn trên OA"
                              : "Công khai trên OA"}
                          </Badge>
                        )}
                        {t.platform === "facebook_page" && t.state === "published" && (
                          <Badge
                            tone={t.platform_payload?.published === false ? "amber" : "green"}
                          >
                            {t.platform_payload?.published === false
                              ? "Đang ẩn (Chỉ Admin)"
                              : "Công khai trên Fanpage"}
                          </Badge>
                        )}
                        <span className="text-[11px] text-slate-400 font-mono">
                          Bài #{t.post_id} • Kênh #{t.id}
                        </span>
                        {t.published_at && (
                          <span className="text-[11px] text-emerald-700 font-semibold">
                            • Đăng lúc {formatDateTimeVi(t.published_at)}
                          </span>
                        )}
                        {t.manually_shared_at && (
                          <span className="text-[11px] text-emerald-700 font-semibold">
                            • Đã chia sẻ lúc {formatDateTimeVi(t.manually_shared_at)}
                          </span>
                        )}
                        {t.last_synced_at && (
                          <span className="text-[11px] text-sky-700 font-semibold">
                            • Đồng bộ gần nhất {formatDateTimeVi(t.last_synced_at)}
                            {t.last_sync_summary?.changed_fields &&
                            t.last_sync_summary.changed_fields.length > 0
                              ? ` (${t.last_sync_summary.changed_fields.join(", ")})`
                              : ""}
                          </span>
                        )}
                        {t.platform === "zalo_personal" && (
                          <span className="text-[11px] text-slate-500">
                            • Chỉ xác minh trạng thái QR & xác nhận thủ công (Zalo cá nhân không có API đọc bài)
                          </span>
                        )}
                        {t.active_job?.available_at && t.state === "queued" && (
                          <span className="text-[11px] text-sky-700 font-semibold">
                            • Lịch chạy: {formatDateTimeVi(t.active_job.available_at)}
                          </span>
                        )}
                      </div>

                      {eff.title && (
                        <h3 className="text-sm font-extrabold text-slate-900 truncate">
                          {eff.title}
                        </h3>
                      )}
                      {t.platform === "zalo_oa" && eff.description.trim() && (
                        <p className="text-[11px] font-medium text-sky-800 line-clamp-1">
                          Tóm tắt: {eff.description}
                        </p>
                      )}
                      <p className="text-xs text-slate-600 line-clamp-2 whitespace-pre-line">
                        {eff.body || "(Chưa có nội dung văn bản)"}
                      </p>

                      {/* External link / ID or Error alert */}
                      <div className="flex flex-wrap items-center gap-3 pt-0.5 text-[11px]">
                        {t.external_post_id && (
                          <span className="text-slate-500 font-mono">
                            ID ngoài: <strong>{t.external_post_id}</strong>
                          </span>
                        )}
                        {t.external_url && (
                          <a
                            href={t.external_url}
                            target="_blank"
                            rel="noopener noreferrer"
                            className="inline-flex items-center gap-1 font-bold text-[#1267CC] hover:underline"
                          >
                            Xem bài trên {PLATFORM_LABELS[t.platform]}
                            <ExternalLink className="w-3 h-3" />
                          </a>
                        )}
                        {t.state === "published" && t.platform !== "zalo_personal" && (
                          <span
                            className={`font-semibold ${
                              t.can_remote_edit ? "text-emerald-700" : "text-amber-700"
                            }`}
                          >
                            {t.can_remote_edit
                              ? "• Hỗ trợ sửa trực tiếp qua API"
                              : "• Sửa bằng cách nhân bản / mở trang quản trị"}
                          </span>
                        )}
                      </div>

                      {t.last_error_message && (
                        <div className="rounded-xl border border-rose-200 bg-rose-50 px-3 py-1.5 text-[11px] text-rose-700">
                          <strong>Lỗi gần nhất:</strong> {t.last_error_message}
                        </div>
                      )}
                    </div>

                    {/* Action buttons */}
                    <div className="flex flex-wrap lg:flex-col items-stretch gap-1.5 shrink-0 lg:w-46">
                      {t.state !== "deleted" && (
                        <button
                          type="button"
                          onClick={() => void openEditModal(t)}
                          className="inline-flex items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-3 py-2 text-xs font-extrabold text-white shadow-2xs hover:from-[#0369A1] hover:to-[#0284C7]"
                        >
                          <Pencil className="w-3.5 h-3.5" />
                          Sửa bài
                        </button>
                      )}

                      <div className="flex flex-wrap items-center gap-1.5">
                        {t.platform === "zalo_personal" && t.state !== "deleted" && (
                          <>
                            <button
                              type="button"
                              onClick={() => void handleQuickGenerateQr(t)}
                              className="flex-1 inline-flex items-center justify-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1.5 text-[11px] font-bold text-sky-800 hover:bg-sky-100"
                            >
                              <QrCode className="w-3.5 h-3.5" />
                              Mã QR
                            </button>
                            {t.state === "manual_share_required" && (
                              <button
                                type="button"
                                onClick={() => void handleMarkZaloShared(t)}
                                title="Đánh dấu đã đăng lên Zalo"
                                className="inline-flex items-center justify-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2 py-1.5 text-[11px] font-bold text-emerald-800 hover:bg-emerald-100"
                              >
                                <UserCheck className="w-3.5 h-3.5" />
                              </button>
                            )}
                          </>
                        )}

                        {t.platform !== "zalo_personal" && t.state === "draft" && (
                          <button
                            type="button"
                            onClick={() => void handlePublishDraftTarget(t)}
                            className="flex-1 inline-flex items-center justify-center gap-1 rounded-lg border border-emerald-200 bg-emerald-50 px-2.5 py-1.5 text-[11px] font-bold text-emerald-800 hover:bg-emerald-100"
                          >
                            <Send className="w-3 h-3" />
                            Đăng ngay
                          </button>
                        )}

                        {t.state === "failed" && t.platform !== "zalo_personal" && (
                          <button
                            type="button"
                            onClick={() => void handleRetryFailed(t)}
                            className="flex-1 inline-flex items-center justify-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-bold text-amber-800 hover:bg-amber-100"
                          >
                            <RotateCcw className="w-3 h-3" />
                            Thử lại
                          </button>
                        )}

                        {t.state === "queued" && t.active_job && (
                          <button
                            type="button"
                            onClick={() => void handleCancelQueuedJob(t)}
                            className="flex-1 inline-flex items-center justify-center gap-1 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] font-bold text-amber-800 hover:bg-amber-100"
                          >
                            <Ban className="w-3 h-3" />
                            Hủy hẹn
                          </button>
                        )}

                        {(t.state === "published" ||
                          t.state === "publishing" ||
                          t.state === "queued_in_inbox") &&
                          t.platform !== "zalo_personal" && (
                            <button
                              type="button"
                              onClick={() => void handleSyncRemoteStatus(t)}
                              title="Đồng bộ trạng thái thật từ nền tảng"
                              className="flex-1 inline-flex items-center justify-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2 py-1.5 text-[11px] font-bold text-slate-700 hover:bg-slate-100"
                            >
                              <RefreshCw className="w-3 h-3" />
                              Đồng bộ
                            </button>
                          )}

                        <button
                          type="button"
                          onClick={() => navigate(`/social/${t.platform}?post_id=${t.post_id}`)}
                          title={`Mở trong trình soạn ${PLATFORM_LABELS[t.platform]}`}
                          className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-[11px] font-bold text-slate-600 hover:bg-slate-100"
                        >
                          <ArrowUpRight className="w-3.5 h-3.5" />
                        </button>

                        {t.state !== "deleted" ? (
                          <button
                            type="button"
                            onClick={() => void handleDeleteOrRemoveTarget(t)}
                            title="Gỡ bài trên trang / Xóa bài"
                            className="inline-flex items-center justify-center rounded-lg border border-rose-200 bg-rose-50 px-2 py-1.5 text-[11px] font-bold text-rose-700 hover:bg-rose-100"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        ) : (
                          <button
                            type="button"
                            onClick={() => void handlePurgeLocalTarget(t)}
                            title="Xóa hẳn bản ghi này khỏi Sota"
                            className="flex-1 inline-flex items-center justify-center gap-1 rounded-lg border border-rose-300 bg-rose-600 px-2.5 py-1.5 text-[11px] font-extrabold text-white hover:bg-rose-700"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                            Xóa khỏi Sota
                          </button>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              );
            })
          )}

          {hasMore && (
            <div className="pt-2 text-center">
              <button
                type="button"
                disabled={loadingMore}
                onClick={() => void fetchPublications(nextCursor)}
                className="inline-flex items-center gap-2 rounded-xl border border-slate-300 bg-white px-5 py-2.5 text-xs font-extrabold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
              >
                {loadingMore && <Loader2 className="w-4 h-4 animate-spin" />}
                Tải thêm bài đăng cũ hơn
              </button>
            </div>
          )}
        </div>
      )}

      {/* 3B. VIEW 2: GROUPED BY PARENT POST (Edit across all channels simultaneously!) */}
      {layoutTab === "by_post" && (
        <div className="space-y-3.5">
          {groupedByPost.length === 0 ? (
            <div className="rounded-2xl border border-dashed border-slate-300 bg-white p-10 text-center text-xs text-slate-500">
              Không có bài viết nào để hiển thị theo nhóm.
            </div>
          ) : (
            groupedByPost.map((group) => {
              const firstMedia = group.media[0];
              return (
                <div
                  key={group.post_id}
                  className="rounded-2xl border border-slate-200 bg-white p-4 sm:p-5 shadow-2xs space-y-3.5"
                >
                  <div className="flex flex-col sm:flex-row sm:items-start justify-between gap-3 border-b border-slate-100 pb-3">
                    <div className="flex items-start gap-3.5 min-w-0">
                      {firstMedia && firstMedia.media_kind === "image" && (
                        <AuthenticatedImage
                          bucket={firstMedia.bucket}
                          filename={firstMedia.filename}
                          spec="240x200x1"
                          className="w-16 h-16 rounded-xl object-cover border border-slate-200 shrink-0"
                        />
                      )}
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-lg bg-slate-100 px-2 py-0.5 text-[11px] font-mono font-bold text-slate-700">
                            Bài gốc #{group.post_id}
                          </span>
                          <Badge tone={stateBadgeTone(group.post_state)}>
                            {stateLabelVi(group.post_state)}
                          </Badge>
                          <span className="text-[11px] text-slate-400">
                            Đăng trên {group.targets.length} kênh • Cập nhật{" "}
                            {formatDateTimeVi(group.updated_at)}
                          </span>
                        </div>
                        {group.title && (
                          <h3 className="text-sm font-extrabold text-slate-900 mt-1 truncate">
                            {group.title}
                          </h3>
                        )}
                        <p className="text-xs text-slate-600 line-clamp-2 mt-0.5">
                          {group.body_text}
                        </p>
                      </div>
                    </div>

                    <button
                      type="button"
                      onClick={() => openBatchEditModal(group)}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-3.5 py-2 text-xs font-extrabold text-white hover:from-[#0369A1] hover:to-[#0284C7] shrink-0"
                    >
                      <Pencil className="w-3.5 h-3.5" />
                      Sửa đồng loạt ({group.targets.length} kênh)
                    </button>
                  </div>

                  {/* Per-channel chips inside this parent post */}
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                    {group.targets.map((t) => (
                      <div
                        key={t.id}
                        className="flex items-center justify-between gap-2 rounded-xl border border-slate-200 bg-slate-50/70 px-3 py-2.5"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <PlatformBrandLogo platform={t.platform} size={28} />
                          <div className="min-w-0">
                            <p className="text-xs font-bold text-slate-900 truncate">
                              {t.platform === "zalo_personal"
                                ? "Zalo cá nhân (QR)"
                                : t.account_display_name || PLATFORM_LABELS[t.platform]}
                            </p>
                            <div className="flex items-center gap-1.5 mt-0.5">
                              <Badge tone={stateBadgeTone(t.state)}>{stateLabelVi(t.state)}</Badge>
                        {isTargetRemoteDeleted(t) && (
                          <Badge tone="red">Không còn trên MXH</Badge>
                        )}
                        {t.platform === "zalo_oa" && t.state === "published" && (
                          <Badge
                            tone={
                              String(t.platform_payload?.status || "show") === "hide"
                                ? "amber"
                                : "green"
                            }
                          >
                            {String(t.platform_payload?.status || "show") === "hide"
                              ? "Đang ẩn trên OA"
                              : "Công khai trên OA"}
                          </Badge>
                        )}
                              {t.external_url && (
                                <a
                                  href={t.external_url}
                                  target="_blank"
                                  rel="noopener noreferrer"
                                  className="text-[11px] font-bold text-[#1267CC] hover:underline inline-flex items-center gap-0.5"
                                >
                                  Mở bài <ExternalLink className="w-3 h-3" />
                                </a>
                              )}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-1 shrink-0">
                          {t.platform !== "zalo_personal" &&
                            (t.state === "published" ||
                              t.state === "publishing" ||
                              t.state === "queued_in_inbox") && (
                              <button
                                type="button"
                                onClick={() => void handleSyncRemoteStatus(t)}
                                className="rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1 text-[11px] font-bold text-sky-800 hover:bg-sky-100 inline-flex items-center gap-1"
                              >
                                <RefreshCw className="w-3 h-3" />
                                Đồng bộ
                              </button>
                            )}
                          <button
                            type="button"
                            onClick={() => void openEditModal(t)}
                            className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:bg-slate-100"
                          >
                            Sửa riêng
                          </button>
                          {t.state !== "deleted" ? (
                            <button
                              type="button"
                              onClick={() => void handleDeleteOrRemoveTarget(t)}
                              className="rounded-lg border border-rose-200 bg-rose-50 p-1.5 text-rose-700 hover:bg-rose-100"
                              title="Gỡ / Xóa"
                            >
                              <Trash2 className="w-3.5 h-3.5" />
                            </button>
                          ) : (
                            <button
                              type="button"
                              onClick={() => void handlePurgeLocalTarget(t)}
                              className="rounded-lg border border-rose-300 bg-rose-600 px-2 py-1 text-[11px] font-bold text-white hover:bg-rose-700 inline-flex items-center gap-1"
                              title="Xóa hẳn bản ghi khỏi Sota"
                            >
                              <Trash2 className="w-3 h-3" />
                              Xóa khỏi Sota
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })
          )}
        </div>
      )}

      {/* 3C. VIEW 3: LIVE REMOTE POSTS FETCHED DIRECTLY FROM PLATFORM API */}
      {layoutTab === "remote_live" && (
        <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-2xs space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h3 className="text-sm font-extrabold text-slate-900">
                Tra cứu bài đang hiển thị thực tế trên Trang ngoài (Live API)
              </h3>
              <p className="text-xs text-slate-500 mt-0.5">
                Đọc danh sách bài đăng trực tiếp từ máy chủ Zalo OA, Meta Graph API hoặc TikTok của
                tài khoản đã kết nối.
              </p>
            </div>

            <div className="flex items-center gap-2">
              <select
                value={liveAccountId}
                onChange={(e) => setLiveAccountId(Number(e.target.value))}
                className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-800"
              >
                <option value={0}>-- Chọn tài khoản đã kết nối --</option>
                {accounts
                  .filter((a) => a.is_active && a.status === "connected")
                  .map((a) => (
                    <option key={a.id} value={a.id}>
                      [{PLATFORM_LABELS[a.platform]}] {a.display_name}
                    </option>
                  ))}
              </select>
              <button
                type="button"
                disabled={!liveAccountId || loadingLive}
                onClick={() => void handleLoadLiveRemotePosts(liveAccountId)}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-3.5 py-2 text-xs font-bold text-white hover:bg-[#0E54A8] disabled:opacity-50"
              >
                <Eye className="w-3.5 h-3.5" />
                Tải từ nền tảng
              </button>
            </div>
          </div>

          {accounts.filter((a) => a.is_active && a.status === "connected").length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 p-8 text-center text-xs text-slate-500">
              Chưa có tài khoản Zalo OA, Facebook Fanpage hoặc TikTok nào đang kết nối. Hãy thêm
              Access Token tại mục <strong>Cấu hình API & Token</strong>.
            </div>
          ) : loadingLive ? (
            <div className="py-10 text-center">
              <Loader2 className="w-6 h-6 animate-spin text-[#1267CC] mx-auto mb-2" />
              <p className="text-xs text-slate-500">Đang truy vấn trực tiếp API nền tảng...</p>
            </div>
          ) : liveItems.length === 0 ? (
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-6 text-center text-xs text-slate-500">
              Chưa có dữ liệu trả về hoặc tài khoản chưa cấp quyền đọc danh sách bài từ xa.
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {liveItems.map((rp, idx) => {
                const extId = String(rp.external_post_id || rp.id || idx);
                const rpTitle = String(rp.title || rp.message || rp.video_description || "(Không tiêu đề)");
                const rpUrl = typeof rp.external_url === "string" ? rp.external_url : typeof rp.permalink_url === "string" ? rp.permalink_url : "";
                return (
                  <div key={extId} className="py-3 flex items-center justify-between gap-3">
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-slate-900 truncate">{rpTitle}</p>
                      <p className="text-[11px] text-slate-500 font-mono">ID: {extId}</p>
                    </div>
                    {rpUrl && (
                      <a
                        href={rpUrl}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-bold text-[#1267CC] hover:bg-blue-50 shrink-0"
                      >
                        Mở trên trang <ExternalLink className="w-3.5 h-3.5" />
                      </a>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}

      {/* =====================================================================
          MODAL 1: SMART SINGLE-CHANNEL POST EDITOR
         ===================================================================== */}
      <Modal
        open={Boolean(editTarget)}
        onClose={() => !savingEdit && setEditTarget(null)}
        title={
          editTarget
            ? `Sửa bài viết — ${
                editTarget.account_display_name || PLATFORM_LABELS[editTarget.platform]
              }`
            : "Sửa bài viết"
        }
        maxWidth="max-w-3xl"
      >
        {editTarget && (
          <div className="space-y-4">
            {/* Title */}
            {(editTarget.platform === "zalo_oa" ||
              editTarget.platform === "tiktok" ||
              !isParentPostLocked) && (
              <div>
                <label className="block text-xs font-bold text-slate-700 mb-1">
                  Tiêu đề {editTarget.platform === "zalo_oa" && <span className="text-rose-600">*</span>}
                </label>
                <input
                  type="text"
                  value={editTitle}
                  onChange={(e) => setEditTitle(e.target.value)}
                  maxLength={editTarget.platform === "tiktok" ? 90 : 150}
                  placeholder="Nhập tiêu đề bài viết..."
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-[#1267CC] focus:outline-none"
                />
              </div>
            )}

            {/* Zalo OA specific fields */}
            {editTarget.platform === "zalo_oa" && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl border border-sky-100 bg-sky-50/50 p-3.5">
                <div className="sm:col-span-2">
                  <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                    <label className="block text-xs font-bold text-slate-700">
                      Mô tả tóm tắt Sapô (tối đa 300 ký tự){" "}
                      <span className="text-rose-600">*</span>
                    </label>
                    <div className="flex items-center gap-3">
                      <button
                        type="button"
                        onClick={() => {
                          const extracted = extractSummaryFromBody(editBody, 300);
                          if (!extracted) {
                            toast.info("Vui lòng nhập nội dung bài viết trước khi tự trích tóm tắt.");
                            return;
                          }
                          setEditDesc(extracted);
                        }}
                        className="text-[11px] font-semibold text-[#1267CC] hover:underline"
                      >
                        Tự trích từ nội dung
                      </button>
                      <span className="text-[11px] text-slate-500">{editDesc.length}/300</span>
                    </div>
                  </div>
                  <textarea
                    rows={2}
                    maxLength={300}
                    value={editDesc}
                    onChange={(e) => setEditDesc(e.target.value)}
                    placeholder="Mặc định để trống (có thể lưu nháp trống; bắt buộc nhập trước khi đăng/cập nhật lên Zalo OA)..."
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs focus:border-[#1267CC] focus:outline-none"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Bút danh / Tác giả
                  </label>
                  <input
                    type="text"
                    maxLength={50}
                    value={editAuthor}
                    onChange={(e) => setEditAuthor(e.target.value)}
                    placeholder="VD: TITKUL"
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs"
                  />
                </div>
                <div className="sm:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
                  <button
                    type="button"
                    onClick={() => setEditZaloStatus("show")}
                    className={`rounded-xl border px-3 py-2 text-left text-xs font-bold transition ${
                      editZaloStatus === "show"
                        ? "border-emerald-500 bg-emerald-50 text-emerald-900 ring-2 ring-emerald-500/20"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    🌐 Xuất bản luôn (Hiển thị công khai)
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditZaloStatus("hide")}
                    className={`rounded-xl border px-3 py-2 text-left text-xs font-bold transition ${
                      editZaloStatus === "hide"
                        ? "border-amber-500 bg-amber-50 text-amber-900 ring-2 ring-amber-500/20"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    👁️‍🗨️ Đăng ẩn trên Zalo OA
                  </button>
                </div>
                <div className="flex items-center gap-4 pt-2">
                  <label className="flex items-center gap-2 text-xs font-semibold text-slate-700">
                    <Switch
                      checked={editZaloComment === "show"}
                      onChange={(v) => setEditZaloComment(v ? "show" : "hide")}
                    />
                    Cho bình luận
                  </label>
                </div>
              </div>
            )}

            {/* Main Body / Caption */}
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Nội dung bài đăng / Caption <span className="text-rose-600">*</span>
              </label>
              <textarea
                rows={7}
                value={editBody}
                onChange={(e) => setEditBody(e.target.value)}
                placeholder="Nhập nội dung bài viết..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm leading-relaxed focus:border-[#1267CC] focus:outline-none"
              />
            </div>

            {/* Facebook Fanpage extra options */}
            {editTarget.platform === "facebook_page" && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl border border-indigo-100 bg-indigo-50/40 p-3.5">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Hashtags (cách nhau bởi dấu cách)
                  </label>
                  <input
                    type="text"
                    value={editFbHashtags}
                    onChange={(e) => setEditFbHashtags(e.target.value)}
                    placeholder="#TitKul #ThongBao"
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs"
                  />
                </div>
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Liên kết đính kèm (HTTPS tùy chọn)
                  </label>
                  <input
                    type="url"
                    value={editFbLink}
                    onChange={(e) => setEditFbLink(e.target.value)}
                    placeholder="https://titkul.vn"
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs"
                  />
                </div>
                <div className="sm:col-span-2 grid grid-cols-1 sm:grid-cols-2 gap-2.5 pt-1">
                  <button
                    type="button"
                    onClick={() => setEditFbPublished(true)}
                    className={`rounded-xl border px-3 py-2 text-left text-xs font-bold transition ${
                      editFbPublished
                        ? "border-emerald-500 bg-emerald-50 text-emerald-900 ring-2 ring-emerald-500/20"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    🌐 Xuất bản công khai trên Fanpage
                  </button>
                  <button
                    type="button"
                    onClick={() => setEditFbPublished(false)}
                    className={`rounded-xl border px-3 py-2 text-left text-xs font-bold transition ${
                      !editFbPublished
                        ? "border-amber-500 bg-amber-50 text-amber-900 ring-2 ring-amber-500/20"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    🔒 Đăng ẩn / Riêng tư Admin
                  </button>
                </div>
              </div>
            )}

            {/* TikTok extra options */}
            {editTarget.platform === "tiktok" && (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 rounded-xl border border-slate-200 bg-slate-50 p-3.5">
                <div>
                  <label className="block text-xs font-bold text-slate-700 mb-1">
                    Chế độ đăng TikTok
                  </label>
                  <select
                    value={editTiktokMode}
                    onChange={(e) =>
                      setEditTiktokMode(e.target.value as "DIRECT_POST" | "MEDIA_UPLOAD")
                    }
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold"
                  >
                    <option value="MEDIA_UPLOAD">Gửi vào hộp thư TikTok (MEDIA_UPLOAD)</option>
                    <option value="DIRECT_POST">Đăng trực tiếp (DIRECT_POST)</option>
                  </select>
                </div>
                {editTiktokMode === "DIRECT_POST" && (
                  <div>
                    <label className="block text-xs font-bold text-slate-700 mb-1">
                      Quyền hiển thị (Privacy)
                    </label>
                    <select
                      value={editTiktokPrivacy}
                      onChange={(e) => setEditTiktokPrivacy(e.target.value)}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold"
                    >
                      <option value="SELF_ONLY">Chỉ mình tôi (SELF_ONLY)</option>
                      <option value="MUTUAL_FOLLOW_FRIENDS">Bạn bè theo dõi nhau</option>
                      <option value="FOLLOWER_OF_CREATOR">Người theo dõi</option>
                      <option value="PUBLIC_TO_EVERYONE">Công khai tất cả</option>
                    </select>
                  </div>
                )}
              </div>
            )}

            {/* SECTION 1: IMAGE ATTACHMENTS (F1 — Strictly separated from Video!) */}
            <SocialMediaEditor
              editor={editMediaEditor}
              platform={editTarget.platform}
              isZaloOa={editTarget.platform === "zalo_oa"}
              isFacebookPage={editTarget.platform === "facebook_page"}
              allowVideo={false}
              disabled={
                savingEdit ||
                (editAttachmentMode === "video" && Boolean(editVideoEditor.video))
              }
              lockReason={
                editAttachmentMode === "video" && editVideoEditor.video
                  ? "Đang ở chế độ Bài Video bên dưới — bộ ảnh không gửi lẫn cùng video."
                  : undefined
              }
              warningBanner={
                editTarget.platform === "facebook_page" && editTarget.state === "published"
                  ? "Giới hạn Meta Graph API: Bài Facebook Fanpage đã đăng chỉ cập nhật được nội dung chữ qua API, không cho phép thêm, xóa hoặc đổi ảnh/video từ xa. Nếu bạn thay đổi media ở đây, hãy dùng nút 'Nhân bản thành bài nháp mới' hoặc 'Nhân bản & Đăng bản mới' bên dưới."
                  : undefined
              }
            />

            {/* SECTION 2: DEDICATED VIDEO SECTION (F2 — No Cloudflare R2, separated from Images!) */}
            <SocialVideoSection
              videoEditor={editVideoEditor}
              mode={editAttachmentMode}
              onModeChange={setEditAttachmentMode}
              hasGalleryImages={editMedia.length > 0}
              activeChannels={[editTarget.platform]}
              disabled={savingEdit}
            />

            {/* Optional reschedule picker when editing a draft/queued/failed OAuth target */}
            {editTarget.state !== "published" && editTarget.platform !== "zalo_personal" && (
              <div className="flex flex-col sm:flex-row sm:items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3.5 py-2.5">
                <span className="text-xs font-bold text-slate-700 shrink-0">
                  Đặt / Đổi giờ hẹn đăng (tùy chọn):
                </span>
                <input
                  type="datetime-local"
                  value={editRescheduleDt}
                  onChange={(e) => setEditRescheduleDt(e.target.value)}
                  className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs"
                />
                {editRescheduleDt && (
                  <button
                    type="button"
                    disabled={savingEdit}
                    onClick={() => void handleSaveTargetChanges("reschedule")}
                    className="inline-flex items-center gap-1 rounded-lg bg-sky-700 px-3 py-1.5 text-xs font-bold text-white hover:bg-sky-800"
                  >
                    Lưu & Hẹn giờ mới
                  </button>
                )}
              </div>
            )}

            {/* Primary Action Footer */}
            <div className="sticky -bottom-6 -mx-6 px-6 py-3.5 bg-white/95 backdrop-blur-xs flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 mt-4">
              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={savingEdit}
                  onClick={() => void handleCloneAsNewPost(false)}
                  className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-700 hover:bg-slate-50"
                >
                  <CopyPlus className="w-3.5 h-3.5" />
                  Nhân bản thành bài nháp mới
                </button>
                {(editTarget.platform === "zalo_personal" ||
                  editTarget.social_account_id > 0) && (
                  <button
                    type="button"
                    disabled={savingEdit}
                    onClick={() => void handleCloneAsNewPost(true)}
                    className="inline-flex items-center gap-1.5 rounded-xl border border-sky-200 bg-sky-50 px-3 py-2 text-xs font-bold text-[#1267CC] hover:bg-sky-100"
                  >
                    <CopyPlus className="w-3.5 h-3.5" />
                    {editTarget.platform === "zalo_personal"
                      ? "Nhân bản & Tạo QR mới"
                      : "Nhân bản & Đăng bản mới"}
                  </button>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  type="button"
                  disabled={savingEdit}
                  onClick={() => setEditTarget(null)}
                  className="rounded-xl border border-slate-200 px-3.5 py-2 text-xs font-bold text-slate-600 hover:bg-slate-100"
                >
                  Đóng
                </button>

                {editTarget.platform === "zalo_personal" ? (
                  <>
                    <button
                      type="button"
                      disabled={savingEdit}
                      onClick={() => void handleSaveTargetChanges("save")}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-sky-300 bg-sky-50 px-3.5 py-2 text-xs font-extrabold text-[#0284C7] hover:bg-sky-100"
                    >
                      <Save className="w-3.5 h-3.5" />
                      Lưu thay đổi
                    </button>
                    <button
                      type="button"
                      disabled={savingEdit}
                      onClick={() => void handleSaveTargetChanges("regen_qr")}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-4 py-2 text-xs font-extrabold text-white hover:from-[#0369A1] hover:to-[#0284C7]"
                    >
                      {savingEdit ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <QrCode className="w-4 h-4" />
                      )}
                      Lưu & Tạo Mã QR
                    </button>
                  </>
                ) : editTarget.state === "published" ? (
                  editTarget.can_remote_edit ? (
                    <button
                      type="button"
                      disabled={savingEdit || hasPublishedFacebookMediaChanged}
                      title={
                        hasPublishedFacebookMediaChanged
                          ? "Meta Graph API không cho sửa ảnh của bài đã đăng. Hãy dùng nút Nhân bản bên trái hoặc khôi phục bộ ảnh cũ."
                          : undefined
                      }
                      onClick={() => void handleSaveTargetChanges("save")}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-xs font-extrabold text-white hover:bg-emerald-700 disabled:opacity-45"
                    >
                      {savingEdit ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <Save className="w-4 h-4" />
                      )}
                      Cập nhật bài đã đăng lên Trang (API)
                    </button>
                  ) : null
                ) : (
                  <>
                    <button
                      type="button"
                      disabled={savingEdit}
                      onClick={() => void handleSaveTargetChanges("save")}
                      className="inline-flex items-center gap-1.5 rounded-xl border border-[#1267CC] bg-blue-50 px-3.5 py-2 text-xs font-extrabold text-[#1267CC] hover:bg-blue-100"
                    >
                      <Save className="w-3.5 h-3.5" />
                      Lưu thay đổi
                    </button>
                    <button
                      type="button"
                      disabled={savingEdit}
                      onClick={() => void handleSaveTargetChanges("publish_now")}
                      className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-extrabold text-white hover:bg-[#0E54A8]"
                    >
                      {savingEdit ? (
                        <Loader2 className="w-4 h-4 animate-spin" />
                      ) : (
                        <Send className="w-3.5 h-3.5" />
                      )}
                      Lưu & Đăng ngay
                    </button>
                  </>
                )}
              </div>
            </div>
          </div>
        )}
      </Modal>

      {/* =====================================================================
          MODAL 2: MULTI-CHANNEL BATCH EDIT (Update 1 post across all its pages!)
         ===================================================================== */}
      <Modal
        open={Boolean(batchPost)}
        onClose={() => !savingBatch && setBatchPost(null)}
        title={
          batchPost
            ? `Sửa đồng loạt bài viết #${batchPost.post_id} trên các kênh`
            : "Sửa đồng loạt đa kênh"
        }
        subtitle="Chỉnh sửa nội dung 1 lần và tích chọn các kênh muốn áp dụng thay đổi ngay lập tức."
        maxWidth="max-w-2xl"
      >
        {batchPost && (
          <form onSubmit={(e) => void handleSaveBatchAcrossChannels(e)} className="space-y-4">
            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1.5">
                Chọn các trang/kênh muốn áp dụng thay đổi:
              </label>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                {batchPost.targets.map((t) => {
                  const checked = Boolean(batchSelectedTargetIds[t.id]);
                  return (
                    <button
                      key={t.id}
                      type="button"
                      onClick={() =>
                        setBatchSelectedTargetIds((prev) => ({ ...prev, [t.id]: !checked }))
                      }
                      className={`flex items-center justify-between gap-2 rounded-xl border p-2.5 text-left transition ${
                        checked
                          ? "border-[#1267CC] bg-blue-50/70 ring-1 ring-[#1267CC]/20"
                          : "border-slate-200 bg-white opacity-70"
                      }`}
                    >
                      <div className="flex items-center gap-2 min-w-0">
                        <PlatformBrandLogo platform={t.platform} size={26} />
                        <div className="min-w-0">
                          <p className="text-xs font-bold text-slate-900 truncate">
                            {t.account_display_name || PLATFORM_LABELS[t.platform]}
                          </p>
                          <p className="text-[10px] text-slate-500">{stateLabelVi(t.state)}</p>
                        </div>
                      </div>
                      <input
                        type="checkbox"
                        readOnly
                        checked={checked}
                        className="h-4 w-4 accent-[#1267CC]"
                      />
                    </button>
                  );
                })}
              </div>
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Tiêu đề chung (dùng cho Zalo OA & TikTok)
              </label>
              <input
                type="text"
                maxLength={150}
                value={batchTitle}
                onChange={(e) => setBatchTitle(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-sm focus:border-[#1267CC] focus:outline-none"
              />
            </div>

            <div>
              <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                <label className="block text-xs font-bold text-slate-700">
                  Tóm tắt Sapô (dành cho kênh Zalo OA)
                </label>
                <div className="flex items-center gap-3">
                  <button
                    type="button"
                    onClick={() => {
                      const extracted = extractSummaryFromBody(batchBody, 300);
                      if (!extracted) {
                        toast.info("Vui lòng nhập nội dung bài viết trước khi tự trích tóm tắt.");
                        return;
                      }
                      setBatchDesc(extracted);
                    }}
                    className="text-[11px] font-semibold text-[#1267CC] hover:underline"
                  >
                    Tự trích từ nội dung
                  </button>
                  <span className="text-[11px] text-slate-400">{batchDesc.length}/300</span>
                </div>
              </div>
              <textarea
                rows={2}
                maxLength={300}
                value={batchDesc}
                onChange={(e) => setBatchDesc(e.target.value)}
                placeholder="Mặc định để trống (có thể lưu nháp trống; bắt buộc nhập khi cập nhật bài đã đăng lên Zalo OA)..."
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2 text-xs focus:border-[#1267CC] focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-bold text-slate-700 mb-1">
                Nội dung bài viết mới <span className="text-rose-600">*</span>
              </label>
              <textarea
                rows={7}
                required
                value={batchBody}
                onChange={(e) => setBatchBody(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm leading-relaxed focus:border-[#1267CC] focus:outline-none"
              />
            </div>

            <div className="sticky -bottom-6 -mx-6 px-6 py-3.5 bg-white/95 backdrop-blur-xs flex items-center justify-end gap-2 border-t border-slate-200 mt-4">
              <button
                type="button"
                onClick={() => setBatchPost(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-bold text-slate-600 hover:bg-slate-100"
              >
                Hủy
              </button>
              <button
                type="submit"
                disabled={savingBatch}
                className="inline-flex items-center gap-1.5 rounded-xl bg-[#1267CC] px-4 py-2 text-xs font-extrabold text-white hover:bg-[#0E54A8]"
              >
                {savingBatch ? (
                  <Loader2 className="w-4 h-4 animate-spin" />
                ) : (
                  <Save className="w-4 h-4" />
                )}
                Áp dụng thay đổi cho các kênh đã chọn
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* =====================================================================
          MODAL 3: ZALO PERSONAL QR SCANNER MODAL
         ===================================================================== */}
      <Modal
        open={Boolean(qrModal)}
        onClose={() => setQrModal(null)}
        title="Quét Mã QR để đăng lên Zalo Cá nhân"
        subtitle="Dùng camera điện thoại hoặc Zalo quét mã để sao chép nội dung và tải ảnh trong 5 giây."
        maxWidth="max-w-md"
      >
        {qrModal && (
          <div className="text-center space-y-4">
            <div className="mx-auto w-56 h-56 rounded-2xl border border-slate-200 bg-white p-3 shadow-xs">
              <img
                src={toSameOriginSharePath(qrModal.qr_png_url)}
                alt="Zalo Share QR"
                referrerPolicy="no-referrer"
                className="w-full h-full object-contain"
              />
            </div>
            <p className="text-xs text-slate-500">
              Hết hạn lúc: <strong>{formatDateTimeVi(qrModal.expires_at)}</strong>
            </p>
            <div className="flex items-center justify-center gap-2">
              <a
                href={toSameOriginSharePath(qrModal.share_url)}
                target="_blank"
                rel="noopener noreferrer"
                className="inline-flex items-center gap-1.5 rounded-xl bg-gradient-to-r from-[#0284C7] to-[#0EA5E9] px-4 py-2 text-xs font-bold text-white hover:from-[#0369A1] hover:to-[#0284C7]"
              >
                Mở trang chia sẻ di động <ExternalLink className="w-3.5 h-3.5" />
              </a>
              <button
                type="button"
                onClick={() => setQrModal(null)}
                className="rounded-xl border border-slate-200 px-4 py-2 text-xs font-bold text-slate-700 hover:bg-slate-100"
              >
                Đóng
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

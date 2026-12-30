import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import {
  AlertTriangle,
  Bookmark,
  Check,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Disc3,
  Film,
  Heart,
  Images,
  Inbox,
  Info,
  Loader2,
  MessageCircle,
  Music2,
  Pause,
  Play,
  Send,
  Share2,
  ShieldAlert,
  Sparkles,
  Star,
  Wand2,
  X,
} from "lucide-react";
import { apiFetch } from "../lib/api";
import type { SocialAccount, SocialCapability, SocialTarget } from "../lib/types";
import {
  type EditableSocialMediaItem,
  SocialMediaEditor,
  TIKTOK_MAX_MEDIA_SLOTS,
  serializeMediaPayload,
  useSocialMedia,
} from "./SocialMediaEditor";
import {
  type EditableVideoItem,
  type SocialAttachmentMode,
  SocialVideoSection,
  useSocialVideo,
} from "./SocialVideoSection";
import { AuthenticatedImage, Badge, Switch } from "./UiKit";

export type TikTokVideoReshapeMode =
  | "keep"
  | "9:16_pad_blur"
  | "9:16_pad_black"
  | "9:16_crop";

export type TikTokImageReshapeMode =
  | "keep"
  | "9:16_pad_blur"
  | "9:16_pad_black"
  | "9:16_crop"
  | "3:4_pad_blur"
  | "3:4_crop"
  | "1:1_pad_blur";

export interface TikTokCreatorInfoData {
  account_id?: number;
  platform?: string;
  audit_approved?: boolean;
  creator_username?: string | null;
  creator_nickname?: string | null;
  creator_avatar_url?: string | null;
  privacy_level_options?: string[];
  effective_privacy_level_options?: string[];
  comment_disabled?: boolean;
  duet_disabled?: boolean;
  stitch_disabled?: boolean;
  max_video_post_duration_sec?: number | null;
}

export interface TikTokCmlTrack {
  song_clip_id: string;
  title: string;
  artist: string;
  duration_sec: number;
  preview_url: string | null;
  cover_url: string | null;
}

export interface TikTokCmlResponse {
  available: boolean;
  reason_code?: string;
  message?: string;
  region_code?: string;
  time_window?: number;
  items: TikTokCmlTrack[];
}

export interface TikTokReshapeResponse {
  bucket: string;
  filename: string;
  media_kind: "image" | "video";
  mime_type: string;
  size_bytes: number;
  width: number;
  height: number;
  duration_sec: number | null;
  reshaped: boolean;
}

export interface TikTokFormState {
  postMode: "DIRECT_POST" | "MEDIA_UPLOAD";
  privacyLevel: string; // MUST default to "" — never implicitly pre-selected!
  allowComment: boolean;
  allowDuet: boolean;
  allowStitch: boolean;
  autoAddMusic: boolean;
  musicSoundId: string;
  selectedMusicTitle: string;
  selectedMusicArtist: string;
  photoCoverIndex: number;
  videoCoverSec: number;
  reshapeVideoMode: TikTokVideoReshapeMode;
  reshapeImageMode: TikTokImageReshapeMode;
  commercialDisclosure: boolean;
  brandOrganicToggle: boolean;
  brandContentToggle: boolean;
  isAigc: boolean;
}

export const DEFAULT_TIKTOK_FORM_STATE: TikTokFormState = {
  postMode: "DIRECT_POST",
  privacyLevel: "",
  allowComment: true,
  allowDuet: true,
  allowStitch: true,
  autoAddMusic: true,
  musicSoundId: "",
  selectedMusicTitle: "",
  selectedMusicArtist: "",
  photoCoverIndex: 0,
  videoCoverSec: 0,
  reshapeVideoMode: "keep",
  reshapeImageMode: "keep",
  commercialDisclosure: false,
  brandOrganicToggle: false,
  brandContentToggle: false,
  isAigc: false,
};

export const TIKTOK_PRIVACY_LABELS: Record<string, string> = {
  PUBLIC_TO_EVERYONE: "Công khai với mọi người (Public)",
  MUTUAL_FOLLOW_FRIENDS: "Bạn bè theo dõi chung (Friends)",
  FOLLOWER_OF_CREATOR: "Người theo dõi kênh (Followers)",
  SELF_ONLY: "Chỉ mình tôi (Riêng tư — Self Only)",
};

const ALL_PRIVACY_KEYS = [
  "PUBLIC_TO_EVERYONE",
  "FOLLOWER_OF_CREATOR",
  "MUTUAL_FOLLOW_FRIENDS",
  "SELF_ONLY",
] as const;

export function deriveTikTokFormStateFromTarget(
  target: SocialTarget | undefined
): TikTokFormState {
  if (!target || !target.platform_payload) {
    return { ...DEFAULT_TIKTOK_FORM_STATE };
  }
  const p = target.platform_payload;
  const postMode =
    String(p.post_mode || "").toUpperCase() === "MEDIA_UPLOAD"
      ? "MEDIA_UPLOAD"
      : "DIRECT_POST";
  const privacyLevel =
    typeof p.privacy_level === "string" ? p.privacy_level.trim().toUpperCase() : "";
  const brandOrganic = Boolean(p.brand_organic_toggle);
  const brandContent = Boolean(p.brand_content_toggle);
  const coverMs =
    typeof p.video_cover_timestamp_ms === "number" && p.video_cover_timestamp_ms >= 0
      ? p.video_cover_timestamp_ms
      : 0;
  const rawVMode = String(p.reshape_video_mode || "keep");
  const reshapeVideoMode: TikTokVideoReshapeMode = (
    ["keep", "9:16_pad_blur", "9:16_pad_black", "9:16_crop"].includes(rawVMode)
      ? rawVMode
      : "keep"
  ) as TikTokVideoReshapeMode;
  const rawIMode = String(p.reshape_image_mode || "keep");
  const reshapeImageMode: TikTokImageReshapeMode = (
    [
      "keep",
      "9:16_pad_blur",
      "9:16_pad_black",
      "9:16_crop",
      "3:4_pad_blur",
      "3:4_crop",
      "1:1_pad_blur",
    ].includes(rawIMode)
      ? rawIMode
      : "keep"
  ) as TikTokImageReshapeMode;

  return {
    postMode,
    privacyLevel: brandContent && privacyLevel === "SELF_ONLY" ? "" : privacyLevel,
    allowComment: p.disable_comment === true ? false : true,
    allowDuet: p.disable_duet === true ? false : true,
    allowStitch: p.disable_stitch === true ? false : true,
    autoAddMusic: p.auto_add_music === false ? false : true,
    musicSoundId: typeof p.music_sound_id === "string" ? p.music_sound_id : "",
    selectedMusicTitle: "",
    selectedMusicArtist: "",
    photoCoverIndex:
      typeof p.photo_cover_index === "number" && p.photo_cover_index >= 0
        ? Math.trunc(p.photo_cover_index)
        : 0,
    videoCoverSec: Math.round((coverMs / 1000) * 10) / 10,
    reshapeVideoMode,
    reshapeImageMode,
    commercialDisclosure: brandOrganic || brandContent,
    brandOrganicToggle: brandOrganic,
    brandContentToggle: brandContent,
    isAigc: Boolean(p.is_aigc),
  };
}

/**
 * Strictly builds base `SocialPost` fields for TikTok without leaking cross-mode media or text.
 */
export function buildTikTokBasePostFields(
  attachmentMode: SocialAttachmentMode,
  photoTitle: string,
  textBody: string,
  mediaItems: EditableSocialMediaItem[],
  videoItem: EditableVideoItem | null
): {
  title: string | null;
  body_text: string;
  media: Array<{ bucket: string; filename: string; caption?: string; alt_text?: string }>;
} {
  if (attachmentMode === "video") {
    const cleanCaption = textBody.trim().slice(0, 2200);
    const videoMedia =
      videoItem && videoItem.bucket && videoItem.filename
        ? [{ bucket: videoItem.bucket, filename: videoItem.filename }]
        : [];
    return {
      title: null,
      body_text: cleanCaption || "Video TikTok",
      media: videoMedia,
    };
  }
  const cleanPhotoTitle = photoTitle.trim().slice(0, 90);
  const cleanPhotoDesc = textBody.trim().slice(0, 4000);
  const photoMedia = serializeMediaPayload(
    mediaItems.filter((m) => m.media_kind === "image"),
    TIKTOK_MAX_MEDIA_SLOTS
  );
  return {
    title: cleanPhotoTitle || null,
    body_text: cleanPhotoDesc || cleanPhotoTitle || "Ảnh trượt TikTok",
    media: photoMedia,
  };
}

/**
 * Strictly builds TikTok `platform_payload` isolating VIDEO vs PHOTO fields and DIRECT_POST vs MEDIA_UPLOAD fields.
 */
export function buildTikTokTargetPayload(
  attachmentMode: SocialAttachmentMode,
  tt: TikTokFormState,
  photoTitle: string,
  textBody: string,
  photoCount: number,
  creatorInfo: TikTokCreatorInfoData | null
): Record<string, unknown> {
  if (attachmentMode === "video") {
    const payload: Record<string, unknown> = {
      media_type: "VIDEO",
      post_mode: tt.postMode,
      caption: textBody.trim().slice(0, 2200),
      reshape_video_mode: tt.reshapeVideoMode,
    };
    if (tt.postMode === "DIRECT_POST") {
      if (tt.privacyLevel) {
        payload.privacy_level = tt.privacyLevel;
      }
      payload.disable_comment = creatorInfo?.comment_disabled ? true : !tt.allowComment;
      payload.disable_duet = creatorInfo?.duet_disabled ? true : !tt.allowDuet;
      payload.disable_stitch = creatorInfo?.stitch_disabled ? true : !tt.allowStitch;
      payload.video_cover_timestamp_ms = Math.max(
        0,
        Math.min(3_600_000, Math.round((tt.videoCoverSec || 0) * 1000))
      );
      payload.is_aigc = Boolean(tt.isAigc);
      if (tt.commercialDisclosure) {
        payload.brand_organic_toggle = Boolean(tt.brandOrganicToggle);
        payload.brand_content_toggle = Boolean(tt.brandContentToggle);
      }
      if (tt.musicSoundId.trim()) {
        payload.music_sound_id = tt.musicSoundId.trim().slice(0, 128);
      }
    }
    return payload;
  }

  const safeCover =
    photoCount > 0
      ? Math.max(0, Math.min(photoCount - 1, Math.trunc(tt.photoCoverIndex || 0)))
      : 0;

  const photoPayload: Record<string, unknown> = {
    media_type: "PHOTO",
    post_mode: tt.postMode,
    title: photoTitle.trim().slice(0, 90),
    description: textBody.trim().slice(0, 4000),
    photo_cover_index: safeCover,
    auto_add_music: Boolean(tt.autoAddMusic),
    reshape_image_mode: tt.reshapeImageMode,
    is_aigc: Boolean(tt.isAigc),
  };
  if (tt.postMode === "DIRECT_POST") {
    if (tt.privacyLevel) {
      photoPayload.privacy_level = tt.privacyLevel;
    }
    photoPayload.disable_comment = creatorInfo?.comment_disabled ? true : !tt.allowComment;
    if (tt.commercialDisclosure) {
      photoPayload.brand_organic_toggle = Boolean(tt.brandOrganicToggle);
      photoPayload.brand_content_toggle = Boolean(tt.brandContentToggle);
    }
    if (tt.musicSoundId.trim()) {
      photoPayload.music_sound_id = tt.musicSoundId.trim().slice(0, 128);
    }
  }
  return photoPayload;
}

export function validateTikTokBeforePublish(opts: {
  attachmentMode: SocialAttachmentMode;
  tt: TikTokFormState;
  photoTitle: string;
  textBody: string;
  imageCount: number;
  video: EditableVideoItem | null;
  creatorInfo: TikTokCreatorInfoData | null;
}): string | null {
  const { attachmentMode, tt, photoTitle, textBody, imageCount, video, creatorInfo } = opts;

  if (attachmentMode === "video") {
    if (!video || !video.filename) {
      return "Vui lòng tải lên 1 tệp Video (.mp4, .mov hoặc .webm) cho Bài Video TikTok.";
    }
    if (!textBody.trim()) {
      return "Vui lòng nhập Caption & Hashtag cho Video TikTok (tối đa 2.200 ký tự).";
    }
    if (textBody.trim().length > 2200) {
      return "Caption Video TikTok vượt quá giới hạn 2.200 ký tự.";
    }
    const maxCreatorDur = creatorInfo?.max_video_post_duration_sec || 600;
    if (video.duration_sec && video.duration_sec > maxCreatorDur) {
      return `Thời lượng video (${Math.round(video.duration_sec)} giây) vượt mức tối đa ${maxCreatorDur} giây của tài khoản TikTok này.`;
    }
  } else {
    if (imageCount === 0) {
      return "Bài Ảnh trượt TikTok cần đính kèm từ 1 đến 35 hình ảnh.";
    }
    if (imageCount > TIKTOK_MAX_MEDIA_SLOTS) {
      return `TikTok PHOTO chỉ hỗ trợ tối đa ${TIKTOK_MAX_MEDIA_SLOTS} ảnh mỗi bài.`;
    }
    if (!photoTitle.trim() && !textBody.trim()) {
      return "Vui lòng nhập Tiêu đề (≤ 90 ký tự) hoặc Mô tả bài ảnh TikTok (≤ 4.000 ký tự).";
    }
    if (photoTitle.trim().length > 90) {
      return "Tiêu đề bài ảnh TikTok tối đa 90 ký tự.";
    }
    if (textBody.trim().length > 4000) {
      return "Mô tả bài ảnh TikTok tối đa 4.000 ký tự.";
    }
  }

  if (tt.postMode === "DIRECT_POST") {
    if (!tt.privacyLevel) {
      return "Theo quy chuẩn TikTok, bạn bắt buộc tự chọn Quyền riêng tư hiển thị trước khi đăng trực tiếp.";
    }
    if (tt.commercialDisclosure) {
      if (!tt.brandOrganicToggle && !tt.brandContentToggle) {
        return "Bạn đang bật Khai báo nội dung thương mại — vui lòng tích ít nhất 1 mục (Thương hiệu của bạn hoặc Nội dung có tài trợ).";
      }
      if (tt.brandContentToggle && tt.privacyLevel === "SELF_ONLY") {
        return "Nội dung có tài trợ (Paid partnership) không được phép đăng ở chế độ riêng tư Chỉ mình tôi (SELF_ONLY).";
      }
    }
  }

  return null;
}

export interface TikTokDedicatedFormProps {
  attachmentMode: SocialAttachmentMode;
  onAttachmentModeChange: (mode: SocialAttachmentMode) => void;
  ttState: TikTokFormState;
  onTtStateChange: React.Dispatch<React.SetStateAction<TikTokFormState>>;
  photoTitle: string;
  onPhotoTitleChange: (val: string) => void;
  textBody: string;
  onTextBodyChange: (val: string) => void;
  mediaEditor: ReturnType<typeof useSocialMedia>;
  videoEditor: ReturnType<typeof useSocialVideo>;
  onVideoPreviewSrcChange: (src: string | null) => void;
  selectedAccount: SocialAccount | undefined;
  capability: SocialCapability | undefined;
  creatorInfo: TikTokCreatorInfoData | null;
  loadingCreatorInfo: boolean;
  onRefreshCreatorInfo: () => void;
  working: boolean;
  onToastSuccess: (msg: string) => void;
  onToastError: (msg: string) => void;
}

export function TikTokDedicatedForm({
  attachmentMode,
  onAttachmentModeChange,
  ttState,
  onTtStateChange,
  photoTitle,
  onPhotoTitleChange,
  textBody,
  onTextBodyChange,
  mediaEditor,
  videoEditor,
  onVideoPreviewSrcChange,
  selectedAccount,
  capability,
  creatorInfo,
  loadingCreatorInfo,
  onRefreshCreatorInfo,
  working,
  onToastSuccess,
  onToastError,
}: TikTokDedicatedFormProps) {
  const [reshapingVideo, setReshapingVideo] = useState(false);
  const [reshapingImages, setReshapingImages] = useState(false);
  const [reshapeProgressText, setReshapeProgressText] = useState("");

  // Commercial Music Library (CML) state
  const [cmlOpen, setCmlOpen] = useState(false);
  const [cmlLoading, setCmlLoading] = useState(false);
  const [cmlRegion, setCmlRegion] = useState("VN");
  const [cmlWindow, setCmlWindow] = useState(7);
  const [cmlGenre, setCmlGenre] = useState("ALL");
  const [cmlSearch, setCmlSearch] = useState("");
  const [cmlResponse, setCmlResponse] = useState<TikTokCmlResponse | null>(null);
  const [playingClipId, setPlayingClipId] = useState<string | null>(null);
  const audioRef = useRef<HTMLAudioElement | null>(null);

  useEffect(() => {
    return () => {
      if (audioRef.current) {
        audioRef.current.pause();
        audioRef.current.src = "";
      }
    };
  }, []);

  // Enforce Creator Info disabled interaction flags automatically
  useEffect(() => {
    if (!creatorInfo) return;
    onTtStateChange((prev) => {
      let changed = false;
      const next = { ...prev };
      if (creatorInfo.comment_disabled && next.allowComment) {
        next.allowComment = false;
        changed = true;
      }
      if (creatorInfo.duet_disabled && next.allowDuet) {
        next.allowDuet = false;
        changed = true;
      }
      if (creatorInfo.stitch_disabled && next.allowStitch) {
        next.allowStitch = false;
        changed = true;
      }
      return changed ? next : prev;
    });
  }, [creatorInfo, onTtStateChange]);

  const auditApproved = Boolean(
    creatorInfo?.audit_approved ?? capability?.audit_approved
  );
  const creatorAllowedPrivacies = useMemo(() => {
    if (
      Array.isArray(creatorInfo?.privacy_level_options) &&
      creatorInfo!.privacy_level_options!.length > 0
    ) {
      return new Set(creatorInfo!.privacy_level_options!.map((s) => s.toUpperCase()));
    }
    const storedOpts = selectedAccount?.capabilities?.privacy_level_options;
    if (Array.isArray(storedOpts) && storedOpts.length > 0) {
      return new Set(storedOpts.map((s) => String(s).toUpperCase()));
    }
    return null;
  }, [creatorInfo, selectedAccount]);

  const maxCreatorVideoDuration = creatorInfo?.max_video_post_duration_sec || 600;
  const creatorNickname =
    creatorInfo?.creator_nickname ||
    creatorInfo?.creator_username ||
    selectedAccount?.display_name ||
    null;

  const loadCommercialMusic = useCallback(
    async (region = cmlRegion, win = cmlWindow, genre = cmlGenre) => {
      setCmlLoading(true);
      try {
        const res = await apiFetch<TikTokCmlResponse>(
          `/api/admin/social/tiktok/commercial-music?region_code=${encodeURIComponent(
            region
          )}&time_window=${win}&limit=100&genre=${encodeURIComponent(genre)}`
        );
        setCmlResponse(res);
      } catch (err) {
        onToastError(
          err instanceof Error ? err.message : "Không tải được Kho Nhạc Thương Mại TikTok"
        );
      } finally {
        setCmlLoading(false);
      }
    },
    [cmlRegion, cmlWindow, cmlGenre, onToastError]
  );

  const cmlFilteredItems = useMemo(() => {
    const items = cmlResponse?.items ?? [];
    const normalize = (s: string) =>
      s
        .normalize("NFD")
        .replace(/[\u0300-\u036f]/g, "")
        .replace(/đ/g, "d")
        .replace(/Đ/g, "D")
        .toLowerCase();
    const q = normalize(cmlSearch.trim());
    if (!q) return items;
    return items.filter((t) => normalize(`${t.title} ${t.artist}`).includes(q));
  }, [cmlResponse, cmlSearch]);

  const togglePreviewAudio = (track: TikTokCmlTrack) => {
    if (!track.preview_url) return;
    if (playingClipId === track.song_clip_id) {
      audioRef.current?.pause();
      setPlayingClipId(null);
      return;
    }
    if (!audioRef.current) {
      audioRef.current = new Audio();
      audioRef.current.onended = () => setPlayingClipId(null);
      audioRef.current.onerror = () => setPlayingClipId(null);
    }
    audioRef.current.pause();
    audioRef.current.src = track.preview_url;
    setPlayingClipId(track.song_clip_id);
    void audioRef.current.play().catch(() => setPlayingClipId(null));
  };

  const handleApplyVideoReshapeNow = async () => {
    const v = videoEditor.video;
    if (!v || !v.bucket || !v.filename || reshapingVideo) return;
    setReshapingVideo(true);
    try {
      const res = await apiFetch<TikTokReshapeResponse>(
        "/api/admin/social/tiktok/reshape-media",
        {
          method: "POST",
          json: {
            bucket: v.bucket,
            filename: v.filename,
            media_kind: "video",
            mode: ttState.reshapeVideoMode,
          },
        }
      );
      videoEditor.revokeCurrentBlob();
      videoEditor.setVideoState((prev) => ({
        bucket: res.bucket,
        filename: res.filename,
        original_name: prev?.original_name || v.filename,
        size_bytes: res.size_bytes,
        duration_sec: res.duration_sec ?? prev?.duration_sec ?? null,
        width: res.width,
        height: res.height,
        video_codec: "h264",
        container: "mp4",
        cover: null,
      }));
      onTtStateChange((prev) => ({ ...prev, reshapeVideoMode: "keep" }));
      onToastSuccess(
        res.reshaped
          ? `Đã chuẩn hóa Video sang khung ${res.width}×${res.height} (H.264 MP4) và cập nhật khung xem trước 9:16!`
          : `Video đã đạt chuẩn TikTok (${res.width}×${res.height}) — không cần mã hóa lại.`
      );
    } catch (err) {
      onToastError(err instanceof Error ? err.message : "Chuẩn hóa Video TikTok thất bại");
    } finally {
      setReshapingVideo(false);
    }
  };

  const handleApplyAllImagesReshapeNow = async () => {
    const readyImgs = mediaEditor.items.filter((m) => m.media_kind === "image");
    if (readyImgs.length === 0 || reshapingImages) return;
    setReshapingImages(true);
    setReshapeProgressText(`0/${readyImgs.length}`);
    try {
      const updatedItems: EditableSocialMediaItem[] = [];
      let reshapedCount = 0;
      for (let i = 0; i < readyImgs.length; i += 1) {
        const img = readyImgs[i];
        setReshapeProgressText(`${i + 1}/${readyImgs.length}`);
        const res = await apiFetch<TikTokReshapeResponse>(
          "/api/admin/social/tiktok/reshape-media",
          {
            method: "POST",
            json: {
              bucket: img.bucket,
              filename: img.filename,
              media_kind: "image",
              mode: ttState.reshapeImageMode,
            },
          }
        );
        if (res.reshaped) reshapedCount += 1;
        updatedItems.push({
          bucket: res.bucket,
          filename: res.filename,
          media_kind: "image",
          caption: img.caption || null,
          alt_text: img.alt_text || null,
        });
      }
      mediaEditor.reset(updatedItems);
      onTtStateChange((prev) => ({ ...prev, reshapeImageMode: "keep" }));
      onToastSuccess(
        reshapedCount > 0
          ? `Đã chuẩn hóa ${reshapedCount}/${readyImgs.length} ảnh sang chuẩn TikTok JPEG và cập nhật khung xem trước!`
          : `Toàn bộ ${readyImgs.length} ảnh đã đạt chuẩn kích thước TikTok.`
      );
    } catch (err) {
      onToastError(err instanceof Error ? err.message : "Chuẩn hóa bộ ảnh TikTok thất bại");
    } finally {
      setReshapingImages(false);
      setReshapeProgressText("");
    }
  };

  const attachedVideo = videoEditor.video;
  const videoDimWarning = useMemo(() => {
    if (!attachedVideo?.width || !attachedVideo?.height) return null;
    const { width: w, height: h } = attachedVideo;
    if (w < 360 || h < 360) {
      return `Độ phân giải hiện tại (${w}×${h}) nhỏ hơn mức tối thiểu 360px của TikTok. Hãy bấm "Áp dụng Reshape & Xem trước ngay" (hoặc hệ thống sẽ tự nâng lên ≥ 360px khi đăng).`;
    }
    if (w > 4096 || h > 4096) {
      return `Độ phân giải hiện tại (${w}×${h}) vượt giới hạn 4096px của TikTok. Hệ thống sẽ tự thu chuẩn về ≤ 1920px H.264.`;
    }
    if (w > h) {
      return `Video đang ở khung ngang (${w}×${h}). Chọn "Dọc 9:16 nền mờ đồng màu" bên dưới để hiển thị tràn màn hình điện thoại đẹp đúng chuẩn TikTok!`;
    }
    return null;
  }, [attachedVideo?.width, attachedVideo?.height]);

  const imageItems = mediaEditor.items.filter((m) => m.media_kind === "image");
  const isInboxVideoDraft =
    attachmentMode === "video" && ttState.postMode === "MEDIA_UPLOAD";
  const isDirectPost = ttState.postMode === "DIRECT_POST";
  const maxVideoSliderSec = Math.max(
    1,
    Math.min(3600, Math.floor((attachedVideo?.duration_sec || 15) * 10) / 10)
  );

  return (
    <div className="space-y-5" data-testid="tiktok-dedicated-composer">
      {/* CREATOR INFO & CONNECTION STATUS BANNER (UX Guideline #1) */}
      <div className="rounded-2xl border border-slate-200 bg-gradient-to-r from-slate-900 via-slate-900 to-rose-950 text-white p-4 shadow-xs">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            {creatorInfo?.creator_avatar_url ? (
              <img
                src={creatorInfo.creator_avatar_url}
                alt={creatorNickname || "TikTok Creator"}
                referrerPolicy="no-referrer"
                className="h-10 w-10 rounded-full border-2 border-[#25F4EE] object-cover shrink-0"
              />
            ) : (
              <div className="h-10 w-10 rounded-full bg-gradient-to-br from-[#25F4EE] to-[#FE2C55] flex items-center justify-center text-slate-950 font-black text-sm shrink-0">
                TT
              </div>
            )}
            <div className="min-w-0">
              {selectedAccount ? (
                <>
                  <div className="flex flex-wrap items-center gap-2">
                    <p className="text-sm font-extrabold truncate">
                      {creatorNickname || selectedAccount.display_name}
                    </p>
                    {creatorInfo?.creator_username && (
                      <span className="text-xs text-[#25F4EE] font-mono">
                        @{creatorInfo.creator_username}
                      </span>
                    )}
                    <span className="rounded-full bg-emerald-500/20 border border-emerald-400/40 px-2 py-0.5 text-[10px] font-bold text-emerald-300">
                      Tối đa {Math.floor(maxCreatorVideoDuration / 60)} phút ({maxCreatorVideoDuration}s) / video
                    </span>
                  </div>
                  <p className="text-[11px] text-slate-300 mt-0.5">
                    {auditApproved
                      ? "Ứng dụng đã qua TikTok Audit — hỗ trợ đăng Công khai & Hộp thư nháp."
                      : "Chế độ Sandbox / Chưa Audit: Đăng trực tiếp chỉ mở quyền Chỉ mình tôi (SELF_ONLY) hoặc gửi Hộp thư nháp."}
                  </p>
                </>
              ) : (
                <>
                  <p className="text-xs sm:text-sm font-extrabold text-amber-300">
                    Chưa kết nối tài khoản TikTok — Đang ở chế độ Xem thử & Soạn nháp
                  </p>
                  <p className="text-[11px] text-slate-300 mt-0.5">
                    Bạn có thể thử nghiệm đầy đủ công cụ Reshape 9:16 & Lưu nháp ngay; cần kết nối tài khoản TikTok trước khi bấm Đăng.
                  </p>
                </>
              )}
            </div>
          </div>

          {selectedAccount && (
            <button
              type="button"
              disabled={loadingCreatorInfo}
              onClick={onRefreshCreatorInfo}
              className="rounded-xl border border-white/20 bg-white/10 px-3 py-1.5 text-[11px] font-bold text-white hover:bg-white/20 disabled:opacity-50"
            >
              {loadingCreatorInfo ? "Đang tải..." : "Làm mới Creator Info"}
            </button>
          )}
        </div>
      </div>

      {/* A) TOP 2-AXIS SELECTOR: POST FORMAT (VIDEO vs PHOTO) + DELIVERY METHOD (DIRECT_POST vs MEDIA_UPLOAD) */}
      <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
        {/* Axis 1: Media Format */}
        <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-3 space-y-2">
          <label className="block text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
            1. Định dạng bài đăng TikTok
          </label>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={working}
              onClick={() => onAttachmentModeChange("video")}
              className={`rounded-xl border p-2.5 text-left transition ${
                attachmentMode === "video"
                  ? "border-slate-900 bg-slate-900 text-white shadow-xs"
                  : "border-slate-200 bg-white text-slate-800 hover:border-slate-300"
              }`}
            >
              <div className="flex items-center gap-1.5 text-xs font-extrabold">
                <Film className="w-4 h-4 text-[#25F4EE] shrink-0" />
                <span>Bài Video</span>
              </div>
              <p
                className={`mt-1 text-[10px] leading-snug ${
                  attachmentMode === "video" ? "text-slate-300" : "text-slate-500"
                }`}
              >
                1 Video · FILE_UPLOAD trực tiếp (không cần R2)
              </p>
            </button>

            <button
              type="button"
              disabled={working}
              onClick={() => onAttachmentModeChange("images")}
              className={`rounded-xl border p-2.5 text-left transition ${
                attachmentMode === "images"
                  ? "border-[#FE2C55] bg-gradient-to-br from-[#FE2C55] to-rose-600 text-white shadow-xs"
                  : "border-slate-200 bg-white text-slate-800 hover:border-slate-300"
              }`}
            >
              <div className="flex items-center gap-1.5 text-xs font-extrabold">
                <Images className="w-4 h-4 shrink-0" />
                <span>Bài Ảnh trượt</span>
              </div>
              <p
                className={`mt-1 text-[10px] leading-snug ${
                  attachmentMode === "images" ? "text-rose-100" : "text-slate-500"
                }`}
              >
                1–35 Ảnh · Kéo thả thứ tự lướt (PULL_FROM_URL)
              </p>
            </button>
          </div>
        </div>

        {/* Axis 2: Delivery Method */}
        <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-3 space-y-2">
          <label className="block text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
            2. Phương thức gửi lên TikTok
          </label>
          <div className="grid grid-cols-2 gap-2">
            <button
              type="button"
              disabled={working}
              onClick={() =>
                onTtStateChange((prev) => ({ ...prev, postMode: "DIRECT_POST" }))
              }
              className={`rounded-xl border p-2.5 text-left transition ${
                isDirectPost
                  ? "border-[#0284C7] bg-sky-50 ring-2 ring-[#0284C7]/20 text-slate-900"
                  : "border-slate-200 bg-white text-slate-700 hover:border-slate-300"
              }`}
            >
              <div className="flex items-center gap-1.5 text-xs font-extrabold">
                <Send className="w-3.5 h-3.5 text-[#0284C7] shrink-0" />
                <span>Đăng trực tiếp</span>
              </div>
              <p className="mt-1 text-[10px] text-slate-500 leading-snug">
                DIRECT_POST · Lên thẳng kênh TikTok
              </p>
            </button>

            <button
              type="button"
              disabled={working}
              onClick={() =>
                onTtStateChange((prev) => ({ ...prev, postMode: "MEDIA_UPLOAD" }))
              }
              className={`rounded-xl border p-2.5 text-left transition ${
                !isDirectPost
                  ? "border-purple-500 bg-purple-50 ring-2 ring-purple-500/20 text-slate-900"
                  : "border-slate-200 bg-white text-slate-700 hover:border-slate-300"
              }`}
            >
              <div className="flex items-center gap-1.5 text-xs font-extrabold">
                <Inbox className="w-3.5 h-3.5 text-purple-600 shrink-0" />
                <span>Gửi Hộp thư nháp</span>
              </div>
              <p className="mt-1 text-[10px] text-slate-500 leading-snug">
                MEDIA_UPLOAD · Ghép nhạc hot trên điện thoại
              </p>
            </button>
          </div>
        </div>
      </div>

      {/* INBOX MODE NOTE FOR VIDEO */}
      {isInboxVideoDraft && (
        <div className="rounded-xl border border-purple-200 bg-purple-50/80 px-3.5 py-2.5 text-xs text-purple-950 flex items-start gap-2.5">
          <Inbox className="w-4 h-4 text-purple-700 shrink-0 mt-0.5" />
          <p className="leading-relaxed font-medium">
            Video sẽ được đẩy thẳng vào Hộp thư thông báo trên ứng dụng TikTok điện thoại để bạn thêm nhạc hot trend và bấm Đăng.
          </p>
        </div>
      )}

      {/* B) MEDIA UPLOADER + DEDICATED TIKTOK RESHAPE STUDIO */}
      {attachmentMode === "video" ? (
        <div className="space-y-3.5">
          <SocialVideoSection
            videoEditor={videoEditor}
            mode="video"
            onModeChange={onAttachmentModeChange}
            hasGalleryImages={false}
            activeChannels={["tiktok"]}
            hideImageCoverPicker={true}
            onPreviewSrcChange={onVideoPreviewSrcChange}
            disabled={working || reshapingVideo}
          />

          {/* Video Dimension Status + Reshape Controls + Frame Cover Timestamp */}
          {attachedVideo && (
            <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 space-y-3.5">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-extrabold text-slate-900 inline-flex items-center gap-1.5">
                    <Wand2 className="w-4 h-4 text-rose-600" />
                    Chuẩn hóa khung hình Video TikTok
                  </span>
                  {attachedVideo.width && attachedVideo.height && (
                    <Badge
                      tone={
                        attachedVideo.width < 360 ||
                        attachedVideo.height < 360 ||
                        attachedVideo.width > 4096 ||
                        attachedVideo.height > 4096
                          ? "red"
                          : attachedVideo.height >= attachedVideo.width
                          ? "green"
                          : "amber"
                      }
                    >
                      Hiện tại: {attachedVideo.width}×{attachedVideo.height}px
                    </Badge>
                  )}
                </div>
              </div>

              {videoDimWarning && (
                <div className="rounded-xl border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-950 flex items-start gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
                  <span>{videoDimWarning}</span>
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-end">
                <div className="sm:col-span-7">
                  <label className="block text-[11px] font-bold text-slate-600 mb-1">
                    Chế độ chuẩn hóa khung hình (`reshape_video_mode`)
                  </label>
                  <select
                    value={ttState.reshapeVideoMode}
                    disabled={working || reshapingVideo}
                    onChange={(e) =>
                      onTtStateChange((prev) => ({
                        ...prev,
                        reshapeVideoMode: e.target.value as TikTokVideoReshapeMode,
                      }))
                    }
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-800"
                  >
                    <option value="keep">
                      Giữ nguyên khung gốc (tự bảo vệ chuẩn 360p–4K H.264)
                    </option>
                    <option value="9:16_pad_blur">
                      Dọc 9:16 nền mờ đồng màu (Chuẩn TikTok)
                    </option>
                    <option value="9:16_pad_black">Dọc 9:16 viền đen</option>
                    <option value="9:16_crop">Dọc 9:16 cắt giữa lấp đầy</option>
                  </select>
                </div>

                <div className="sm:col-span-5">
                  <button
                    type="button"
                    disabled={working || reshapingVideo}
                    onClick={() => void handleApplyVideoReshapeNow()}
                    className="w-full inline-flex items-center justify-center gap-1.5 rounded-xl bg-slate-900 px-3.5 py-2 text-xs font-extrabold text-white hover:bg-slate-800 disabled:opacity-50"
                  >
                    {reshapingVideo ? (
                      <>
                        <Loader2 className="w-3.5 h-3.5 animate-spin text-[#25F4EE]" />
                        Đang xử lý FFmpeg...
                      </>
                    ) : (
                      <>
                        <Wand2 className="w-3.5 h-3.5 text-[#25F4EE]" />
                        Áp dụng Reshape & Xem trước ngay
                      </>
                    )}
                  </button>
                </div>
              </div>

              {/* Video Cover Timestamp Picker (only applicable for DIRECT_POST) */}
              {isDirectPost && (
                <div className="pt-3 border-t border-slate-200/80 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <label className="text-xs font-bold text-slate-800 inline-flex items-center gap-1.5">
                      <Clock className="w-3.5 h-3.5 text-[#0284C7]" />
                      Chọn mốc giây làm Ảnh bìa Video trên kênh
                    </label>
                    <span className="text-[11px] font-mono font-bold text-rose-600">
                      {ttState.videoCoverSec.toFixed(1)}s ({Math.round(ttState.videoCoverSec * 1000)} ms)
                    </span>
                  </div>
                  <div className="flex items-center gap-3">
                    <input
                      type="range"
                      min={0}
                      max={maxVideoSliderSec}
                      step={0.1}
                      disabled={working}
                      value={Math.min(ttState.videoCoverSec, maxVideoSliderSec)}
                      onChange={(e) =>
                        onTtStateChange((prev) => ({
                          ...prev,
                          videoCoverSec: Number(e.target.value),
                        }))
                      }
                      className="flex-1 accent-[#FE2C55]"
                    />
                    <input
                      type="number"
                      min={0}
                      max={maxVideoSliderSec}
                      step={0.1}
                      disabled={working}
                      value={ttState.videoCoverSec}
                      onChange={(e) => {
                        const val = Number(e.target.value);
                        onTtStateChange((prev) => ({
                          ...prev,
                          videoCoverSec: Number.isFinite(val)
                            ? Math.max(0, Math.min(3600, val))
                            : 0,
                        }));
                      }}
                      className="w-20 rounded-lg border border-slate-300 bg-white px-2 py-1 text-xs font-mono font-bold text-right"
                    />
                    <span className="text-xs text-slate-500">giây</span>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-3.5">
          {!capability?.can_publish_image && (
            <div className="rounded-xl border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-950 flex items-start gap-2">
              <AlertTriangle className="w-4 h-4 text-amber-600 shrink-0 mt-0.5" />
              <span>
                Bài <strong>Ảnh trượt TikTok (PHOTO)</strong> tải ảnh qua giao thức{" "}
                <code>PULL_FROM_URL</code> nên cần cấu hình tên miền R2 /{" "}
                <code>TIKTOK_VERIFIED_MEDIA_PREFIXES</code> đã xác minh trên TikTok Developer Portal. (Bài{" "}
                <strong>Video</strong> không cần cấu hình này).
              </span>
            </div>
          )}

          <SocialMediaEditor
            editor={mediaEditor}
            platform="tiktok"
            isTikTok={true}
            maxSlots={TIKTOK_MAX_MEDIA_SLOTS}
            photoCoverIndex={ttState.photoCoverIndex}
            onPhotoCoverIndexChange={(idx) =>
              onTtStateChange((prev) => ({ ...prev, photoCoverIndex: idx }))
            }
            hidePerSlotCaption={true}
            allowVideo={false}
            disabled={working || reshapingImages}
          />

          {/* Photo Reshape & Cover Selector Toolbar */}
          {imageItems.length > 0 && (
            <div className="rounded-2xl border border-slate-200 bg-slate-50/80 p-4 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-extrabold text-slate-900 inline-flex items-center gap-1.5">
                  <Wand2 className="w-4 h-4 text-rose-600" />
                  Chuẩn hóa kích thước Bộ ảnh TikTok ({imageItems.length}/35 ảnh)
                </span>
                <div className="flex items-center gap-2 text-xs">
                  <span className="text-slate-600 font-semibold">Ảnh bìa ngoài kênh:</span>
                  <select
                    value={Math.min(ttState.photoCoverIndex, Math.max(0, imageItems.length - 1))}
                    disabled={working || reshapingImages}
                    onChange={(e) =>
                      onTtStateChange((prev) => ({
                        ...prev,
                        photoCoverIndex: Number(e.target.value),
                      }))
                    }
                    className="rounded-lg border border-rose-300 bg-white px-2.5 py-1 text-xs font-extrabold text-rose-700"
                  >
                    {imageItems.map((_, idx) => (
                      <option key={idx} value={idx}>
                        ★ Ảnh #{idx + 1}
                      </option>
                    ))}
                  </select>
                </div>
              </div>

              <div className="grid grid-cols-1 sm:grid-cols-12 gap-2.5 items-end">
                <div className="sm:col-span-7">
                  <label className="block text-[11px] font-bold text-slate-600 mb-1">
                    Khung hình chuẩn hóa (`reshape_image_mode`)
                  </label>
                  <select
                    value={ttState.reshapeImageMode}
                    disabled={working || reshapingImages}
                    onChange={(e) =>
                      onTtStateChange((prev) => ({
                        ...prev,
                        reshapeImageMode: e.target.value as TikTokImageReshapeMode,
                      }))
                    }
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-bold text-slate-800"
                  >
                    <option value="keep">
                      Giữ tỷ lệ gốc (≤ 1080p JPEG, tự pad mờ nếu &lt; 360px)
                    </option>
                    <option value="9:16_pad_blur">
                      Dọc 9:16 (1080×1920) — Nền mờ đồng màu chuẩn TikTok
                    </option>
                    <option value="9:16_pad_black">
                      Dọc 9:16 (1080×1920) — Viền đen
                    </option>
                    <option value="9:16_crop">
                      Dọc 9:16 (1080×1920) — Cắt giữa lấp đầy
                    </option>
                    <option value="3:4_pad_blur">
                      Dọc 3:4 (1080×1440) — Nền mờ đồng màu
                    </option>
                    <option value="3:4_crop">
                      Dọc 3:4 (1080×1440) — Cắt giữa lấp đầy
                    </option>
                    <option value="1:1_pad_blur">
                      Vuông 1:1 (1080×1080) — Nền mờ đồng màu
                    </option>
                  </select>
                </div>

                <div className="sm:col-span-5">
                  <button
                    type="button"
                    disabled={working || reshapingImages}
                    onClick={() => void handleApplyAllImagesReshapeNow()}
                    className="w-full inline-flex items-center justify-center gap-1.5 rounded-xl bg-gradient-to-r from-[#FE2C55] to-rose-600 px-3.5 py-2 text-xs font-extrabold text-white shadow-2xs hover:opacity-95 disabled:opacity-50"
                  >
                    {reshapingImages ? (
                      <>
                        <Loader2 className="w-3.5 h-3.5 animate-spin" />
                        Đang chuẩn hóa ({reshapeProgressText})...
                      </>
                    ) : (
                      <>
                        <Wand2 className="w-3.5 h-3.5" />
                        Chuẩn hóa toàn bộ ảnh ngay
                      </>
                    )}
                  </button>
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {/* C) DEDICATED TEXT INPUTS PER TIKTOK POST TYPE (NO ZALO SUMMARY BOX!) */}
      {attachmentMode === "video" ? (
        <div>
          <div className="flex items-center justify-between mb-1">
            <label className="text-xs font-bold text-slate-800">
              Caption & Hashtag Video TikTok <span className="text-rose-600">*</span>
            </label>
            <span
              className={`text-[11px] font-mono font-semibold ${
                textBody.length > 2200 ? "text-rose-600 font-bold" : "text-slate-400"
              }`}
            >
              {textBody.length}/2200
            </span>
          </div>
          <textarea
            rows={5}
            maxLength={2200}
            disabled={working}
            value={textBody}
            onChange={(e) => onTextBodyChange(e.target.value.slice(0, 2200))}
            placeholder="Viết caption cuốn hút cho video kèm #hashtag #xuhuong..."
            className="w-full rounded-xl border border-slate-300 p-3.5 text-sm leading-relaxed text-slate-800 focus:border-slate-900 focus:outline-none"
          />
        </div>
      ) : (
        <div className="space-y-3.5">
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-bold text-slate-800">
                Tiêu đề bài Ảnh trượt TikTok
              </label>
              <span className="text-[11px] font-mono text-slate-400">
                {photoTitle.length}/90
              </span>
            </div>
            <input
              type="text"
              maxLength={90}
              disabled={working}
              value={photoTitle}
              onChange={(e) => onPhotoTitleChange(e.target.value.slice(0, 90))}
              placeholder="Tiêu đề nổi bật hiển thị in đậm ngay trên mô tả bộ ảnh (tối đa 90 ký tự)..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm font-bold text-slate-900 focus:border-[#FE2C55] focus:outline-none"
            />
          </div>

          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-bold text-slate-800">
                Mô tả & Hashtag bài Ảnh trượt <span className="text-rose-600">*</span>
              </label>
              <span className="text-[11px] font-mono text-slate-400">
                {textBody.length}/4000
              </span>
            </div>
            <textarea
              rows={6}
              maxLength={4000}
              disabled={working}
              value={textBody}
              onChange={(e) => onTextBodyChange(e.target.value.slice(0, 4000))}
              placeholder="Nhập câu chuyện, chi tiết bộ ảnh (hỗ trợ tối đa 4.000 ký tự) và #hashtag..."
              className="w-full rounded-xl border border-slate-300 p-3.5 text-sm leading-relaxed text-slate-800 focus:border-[#FE2C55] focus:outline-none"
            />
          </div>
        </div>
      )}

      {/* D) TIKTOK MUSIC & COMMERCIAL MUSIC LIBRARY (CML) */}
      {!isInboxVideoDraft && (
        <div className="rounded-2xl border border-slate-200 bg-slate-50/70 p-4 space-y-3.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Music2 className="w-4 h-4 text-[#FE2C55]" />
              <h3 className="text-xs font-extrabold text-slate-900">
                Âm nhạc bài đăng TikTok
              </h3>
            </div>

            {isDirectPost && (
              <button
                type="button"
                disabled={working}
                onClick={() => {
                  const nextOpen = !cmlOpen;
                  setCmlOpen(nextOpen);
                  if (nextOpen && !cmlResponse) {
                    void loadCommercialMusic();
                  }
                }}
                className="inline-flex items-center gap-1.5 rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs font-bold text-slate-800 hover:bg-slate-100"
              >
                <Disc3 className="w-3.5 h-3.5 text-[#FE2C55]" />
                {cmlOpen ? "Thu gọn Kho nhạc CML" : "Chọn từ Kho Nhạc Thương Mại (CML)"}
              </button>
            )}
          </div>

          {attachmentMode === "images" && (
            <div className="flex items-center justify-between gap-3 rounded-xl bg-white border border-slate-200 px-3.5 py-2.5">
              <div>
                <p className="text-xs font-bold text-slate-800">
                  Tự động ghép nhạc xu hướng (`auto_add_music`)
                </p>
                <p className="text-[11px] text-slate-500">
                  TikTok tự động chọn nhạc nền thịnh hành phù hợp với bộ ảnh trượt của bạn.
                </p>
              </div>
              <Switch
                checked={ttState.autoAddMusic}
                disabled={working}
                onChange={(val) =>
                  onTtStateChange((prev) => ({ ...prev, autoAddMusic: val }))
                }
              />
            </div>
          )}

          {isDirectPost && ttState.musicSoundId && (
            <div className="flex items-center justify-between gap-2 rounded-xl border border-emerald-300 bg-emerald-50/80 px-3.5 py-2 text-xs">
              <div className="min-w-0">
                <p className="font-extrabold text-emerald-950 truncate">
                  ♫ Đã chọn nhạc CML:{" "}
                  {ttState.selectedMusicTitle || `Clip #${ttState.musicSoundId}`}
                </p>
                {ttState.selectedMusicArtist && (
                  <p className="text-[11px] text-emerald-800 truncate">
                    Nghệ sĩ: {ttState.selectedMusicArtist} • ID: {ttState.musicSoundId}
                  </p>
                )}
              </div>
              <button
                type="button"
                onClick={() =>
                  onTtStateChange((prev) => ({
                    ...prev,
                    musicSoundId: "",
                    selectedMusicTitle: "",
                    selectedMusicArtist: "",
                  }))
                }
                className="inline-flex items-center gap-1 rounded-lg border border-emerald-300 bg-white px-2.5 py-1 text-[11px] font-bold text-rose-700 hover:bg-rose-50 shrink-0"
              >
                <X className="w-3 h-3" /> Bỏ chọn
              </button>
            </div>
          )}

          {isDirectPost && cmlOpen && (
            <div className="rounded-xl border border-slate-200 bg-white p-3.5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <select
                    value={cmlRegion}
                    onChange={(e) => {
                      const nextReg = e.target.value;
                      setCmlRegion(nextReg);
                      void loadCommercialMusic(nextReg, cmlWindow, cmlGenre);
                    }}
                    className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-bold"
                  >
                    <option value="VN">Khu vực: Việt Nam (VN)</option>
                    <option value="US">Hoa Kỳ (US)</option>
                    <option value="SG">Singapore (SG)</option>
                    <option value="JP">Nhật Bản (JP)</option>
                    <option value="ALL">Toàn cầu (ALL)</option>
                  </select>
                  <select
                    value={cmlWindow}
                    onChange={(e) => {
                      const nextWin = Number(e.target.value);
                      setCmlWindow(nextWin);
                      void loadCommercialMusic(cmlRegion, nextWin, cmlGenre);
                    }}
                    className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-bold"
                  >
                    <option value={1}>Xu hướng 1 ngày</option>
                    <option value={7}>Xu hướng 7 ngày</option>
                    <option value={30}>Xu hướng 30 ngày</option>
                    <option value={90}>Xu hướng 90 ngày</option>
                  </select>
                  <select
                    value={cmlGenre}
                    onChange={(e) => {
                      const nextGenre = e.target.value;
                      setCmlGenre(nextGenre);
                      void loadCommercialMusic(cmlRegion, cmlWindow, nextGenre);
                    }}
                    className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs font-bold"
                  >
                    <option value="ALL">Thể loại: Tất cả</option>
                    <option value="POP">Pop</option>
                    <option value="HIP_HOP/RAP">Hip hop / Rap</option>
                    <option value="R&B/SOUL">R&B / Soul</option>
                    <option value="ELECTRONIC">Electronic</option>
                    <option value="ROCK">Rock</option>
                    <option value="K-POP">K-Pop</option>
                    <option value="LATIN">Latin</option>
                    <option value="COUNTRY">Country</option>
                    <option value="JAZZ">Jazz</option>
                  </select>
                </div>
                <button
                  type="button"
                  disabled={cmlLoading}
                  onClick={() => void loadCommercialMusic()}
                  className="text-xs font-bold text-[#0284C7] hover:underline disabled:opacity-50"
                >
                  {cmlLoading ? "Đang tải..." : "Tải lại danh sách"}
                </button>
              </div>

              {cmlResponse?.available && (
                <div className="relative">
                  <input
                    type="search"
                    value={cmlSearch}
                    onChange={(e) => setCmlSearch(e.target.value)}
                    placeholder="🔍 Tìm theo tên bài hát hoặc ca sĩ..."
                    className="w-full rounded-lg border border-slate-300 px-3 py-1.5 text-xs focus:border-[#FE2C55] focus:outline-none"
                  />
                  <p className="mt-1 text-[11px] text-slate-500">
                    Hiển thị {cmlFilteredItems.length}/{cmlResponse.items.length} bài trong bảng xếp hạng
                    thịnh hành. TikTok chưa mở API tìm toàn bộ kho nhạc, nên Sota tìm trong tối đa 100 bài
                    của từng thể loại / khu vực.
                  </p>
                </div>
              )}

              {cmlLoading ? (
                <div className="py-6 flex items-center justify-center gap-2 text-xs text-slate-500">
                  <Loader2 className="w-4 h-4 animate-spin text-[#FE2C55]" />
                  Đang kết nối Kho Nhạc Thương Mại TikTok...
                </div>
              ) : cmlResponse && !cmlResponse.available ? (
                <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-3 text-xs text-slate-700 flex items-start gap-2.5">
                  <Info className="w-4 h-4 text-[#0284C7] shrink-0 mt-0.5" />
                  <div className="space-y-1">
                    <p className="font-bold text-slate-900">
                      Kho Nhạc Thương Mại (CML) chưa kích hoạt trên App TikTok
                    </p>
                    <p className="leading-relaxed">
                      {cmlResponse.message ||
                        "Ứng dụng TikTok hiện chưa bật scope discovery.cml.read trên TikTok Developer Portal. Bạn vẫn sử dụng bình thường tính năng Tự động ghép nhạc (auto_add_music) hoặc âm thanh gốc của video."}
                    </p>
                  </div>
                </div>
              ) : cmlResponse && cmlResponse.items.length > 0 && cmlFilteredItems.length === 0 ? (
                <div className="py-4 text-center text-xs text-slate-500">
                  Không có bài nào khớp "{cmlSearch}". Thử đổi thể loại, khu vực hoặc khoảng thời gian.
                </div>
              ) : cmlResponse && cmlResponse.items.length > 0 ? (
                <div className="divide-y divide-slate-100 max-h-72 overflow-y-auto">
                  {cmlFilteredItems.map((track) => {
                    const isPlaying = playingClipId === track.song_clip_id;
                    const isSelected = ttState.musicSoundId === track.song_clip_id;
                    return (
                      <div
                        key={track.song_clip_id}
                        className={`py-2 px-2 flex items-center justify-between gap-2.5 rounded-lg ${
                          isSelected ? "bg-emerald-50/70" : "hover:bg-slate-50"
                        }`}
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          {track.cover_url ? (
                            <img
                              src={track.cover_url}
                              alt={track.title}
                              referrerPolicy="no-referrer"
                              className="h-9 w-9 rounded-lg object-cover border border-slate-200 shrink-0"
                            />
                          ) : (
                            <div className="h-9 w-9 rounded-lg bg-slate-900 text-[#25F4EE] flex items-center justify-center shrink-0">
                              <Music2 className="w-4 h-4" />
                            </div>
                          )}
                          <div className="min-w-0">
                            <p className="text-xs font-bold text-slate-900 truncate">
                              {track.title}
                            </p>
                            <p className="text-[11px] text-slate-500 truncate">
                              {track.artist} • {track.duration_sec}s
                            </p>
                          </div>
                        </div>

                        <div className="flex items-center gap-1.5 shrink-0">
                          {track.preview_url && (
                            <button
                              type="button"
                              onClick={() => togglePreviewAudio(track)}
                              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-[11px] font-bold text-slate-700 hover:bg-slate-100"
                            >
                              {isPlaying ? (
                                <>
                                  <Pause className="w-3 h-3 text-rose-600" /> Tạm dừng
                                </>
                              ) : (
                                <>
                                  <Play className="w-3 h-3 text-emerald-600" /> Nghe thử
                                </>
                              )}
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() =>
                              onTtStateChange((prev) => ({
                                ...prev,
                                musicSoundId: track.song_clip_id,
                                selectedMusicTitle: track.title,
                                selectedMusicArtist: track.artist,
                              }))
                            }
                            className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-[11px] font-extrabold ${
                              isSelected
                                ? "bg-emerald-600 text-white"
                                : "bg-slate-900 text-white hover:bg-slate-800"
                            }`}
                          >
                            {isSelected ? (
                              <>
                                <Check className="w-3 h-3" /> Đã chọn
                              </>
                            ) : (
                              "Chọn bài nhạc"
                            )}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              ) : (
                <p className="py-4 text-center text-xs text-slate-400">
                  Không có bài nhạc thịnh hành nào trong khung thời gian này.
                </p>
              )}
            </div>
          )}
        </div>
      )}

      {/* E) TIKTOK UX GUIDELINES MANDATORY SETTINGS FOR DIRECT_POST */}
      {isDirectPost && (
        <div className="rounded-2xl border border-slate-200 bg-white p-4 space-y-4 shadow-2xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-2.5">
            <h3 className="text-xs font-extrabold uppercase tracking-wider text-slate-700">
              Thiết lập Đăng trực tiếp theo chuẩn TikTok
            </h3>
            <Badge tone="blue">TikTok UX Compliant</Badge>
          </div>

          {/* E.2 Privacy Level — MUST default to "" */}
          <div>
            <label className="block text-xs font-bold text-slate-800 mb-1">
              Ai có thể xem bài đăng này? (Quyền riêng tư){" "}
              <span className="text-rose-600">*</span>
            </label>
            <select
              value={ttState.privacyLevel}
              disabled={working}
              onChange={(e) =>
                onTtStateChange((prev) => ({
                  ...prev,
                  privacyLevel: e.target.value,
                }))
              }
              className={`w-full rounded-xl border px-3.5 py-2.5 text-xs font-bold focus:outline-none ${
                !ttState.privacyLevel
                  ? "border-amber-400 bg-amber-50/40 text-slate-800"
                  : "border-slate-300 bg-white text-slate-900"
              }`}
            >
              <option value="">-- Vui lòng chọn quyền riêng tư --</option>
              {ALL_PRIVACY_KEYS.map((pKey) => {
                const disallowedByCreator =
                  creatorAllowedPrivacies !== null &&
                  !creatorAllowedPrivacies.has(pKey);
                const blockedByAudit = pKey !== "SELF_ONLY" && !auditApproved;
                const blockedByBranded =
                  pKey === "SELF_ONLY" &&
                  ttState.commercialDisclosure &&
                  ttState.brandContentToggle;
                const optDisabled =
                  disallowedByCreator || blockedByAudit || blockedByBranded;

                let suffixNote = "";
                if (blockedByBranded) {
                  suffixNote = " — Không khả dụng cho Nội dung có tài trợ";
                } else if (blockedByAudit) {
                  suffixNote = " (Cần App qua TikTok Audit)";
                } else if (disallowedByCreator) {
                  suffixNote = " (Không khả dụng trên tài khoản này)";
                }

                return (
                  <option key={pKey} value={pKey} disabled={optDisabled}>
                    {TIKTOK_PRIVACY_LABELS[pKey]}
                    {suffixNote}
                  </option>
                );
              })}
            </select>
            {!ttState.privacyLevel && (
              <p className="mt-1 text-[11px] font-semibold text-amber-700">
                * Vui lòng tự chọn Quyền riêng tư trước khi bấm Đăng trực tiếp hoặc Hẹn giờ.
              </p>
            )}
          </div>

          {/* E.3 Allowed User Interactions */}
          <div>
            <label className="block text-xs font-bold text-slate-800 mb-2">
              Cho phép người dùng tương tác
            </label>
            <div className="flex flex-wrap items-center gap-4">
              <label
                className={`inline-flex items-center gap-2 text-xs font-semibold ${
                  creatorInfo?.comment_disabled
                    ? "text-slate-400 cursor-not-allowed"
                    : "text-slate-800 cursor-pointer"
                }`}
              >
                <input
                  type="checkbox"
                  disabled={working || Boolean(creatorInfo?.comment_disabled)}
                  checked={creatorInfo?.comment_disabled ? false : ttState.allowComment}
                  onChange={(e) =>
                    onTtStateChange((prev) => ({
                      ...prev,
                      allowComment: e.target.checked,
                    }))
                  }
                  className="rounded border-slate-300 text-slate-900"
                />
                Cho phép Bình luận
                {creatorInfo?.comment_disabled && (
                  <span className="text-[10px] text-slate-400">(Đã tắt trên kênh)</span>
                )}
              </label>

              {attachmentMode === "video" && (
                <>
                  <label
                    className={`inline-flex items-center gap-2 text-xs font-semibold ${
                      creatorInfo?.duet_disabled
                        ? "text-slate-400 cursor-not-allowed"
                        : "text-slate-800 cursor-pointer"
                    }`}
                  >
                    <input
                      type="checkbox"
                      disabled={working || Boolean(creatorInfo?.duet_disabled)}
                      checked={creatorInfo?.duet_disabled ? false : ttState.allowDuet}
                      onChange={(e) =>
                        onTtStateChange((prev) => ({
                          ...prev,
                          allowDuet: e.target.checked,
                        }))
                      }
                      className="rounded border-slate-300 text-slate-900"
                    />
                    Cho phép Duet
                    {creatorInfo?.duet_disabled && (
                      <span className="text-[10px] text-slate-400">(Đã tắt trên kênh)</span>
                    )}
                  </label>

                  <label
                    className={`inline-flex items-center gap-2 text-xs font-semibold ${
                      creatorInfo?.stitch_disabled
                        ? "text-slate-400 cursor-not-allowed"
                        : "text-slate-800 cursor-pointer"
                    }`}
                  >
                    <input
                      type="checkbox"
                      disabled={working || Boolean(creatorInfo?.stitch_disabled)}
                      checked={creatorInfo?.stitch_disabled ? false : ttState.allowStitch}
                      onChange={(e) =>
                        onTtStateChange((prev) => ({
                          ...prev,
                          allowStitch: e.target.checked,
                        }))
                      }
                      className="rounded border-slate-300 text-slate-900"
                    />
                    Cho phép Stitch
                    {creatorInfo?.stitch_disabled && (
                      <span className="text-[10px] text-slate-400">(Đã tắt trên kênh)</span>
                    )}
                  </label>
                </>
              )}
            </div>
          </div>

          {/* E.4 Commercial Content Disclosure */}
          <div className="rounded-xl border border-slate-200 bg-slate-50/70 p-3.5 space-y-3">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-xs font-bold text-slate-900">
                  Khai báo nội dung thương mại (Disclose post content)
                </p>
                <p className="text-[11px] text-slate-500">
                  Bật nếu bài đăng này quảng bá thương hiệu của bạn hoặc hợp tác có tài trợ.
                </p>
              </div>
              <Switch
                checked={ttState.commercialDisclosure}
                disabled={working}
                onChange={(enabled) =>
                  onTtStateChange((prev) => ({
                    ...prev,
                    commercialDisclosure: enabled,
                    ...(!enabled
                      ? { brandOrganicToggle: false, brandContentToggle: false }
                      : {}),
                  }))
                }
              />
            </div>

            {ttState.commercialDisclosure && (
              <div className="space-y-2.5 pt-2 border-t border-slate-200">
                <label className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-white p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    disabled={working}
                    checked={ttState.brandOrganicToggle}
                    onChange={(e) =>
                      onTtStateChange((prev) => ({
                        ...prev,
                        brandOrganicToggle: e.target.checked,
                      }))
                    }
                    className="mt-0.5 rounded border-slate-300 text-slate-900"
                  />
                  <div className="text-xs">
                    <p className="font-bold text-slate-900">
                      Thương hiệu của bạn (Your brand)
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Bạn đang quảng bá cho chính mình hoặc doanh nghiệp của riêng bạn (nhãn &ldquo;Promotional content&rdquo;).
                    </p>
                  </div>
                </label>

                <label className="flex items-start gap-2.5 rounded-xl border border-slate-200 bg-white p-2.5 cursor-pointer">
                  <input
                    type="checkbox"
                    disabled={working}
                    checked={ttState.brandContentToggle}
                    onChange={(e) => {
                      const nextChecked = e.target.checked;
                      onTtStateChange((prev) => ({
                        ...prev,
                        brandContentToggle: nextChecked,
                        privacyLevel:
                          nextChecked && prev.privacyLevel === "SELF_ONLY"
                            ? ""
                            : prev.privacyLevel,
                      }));
                    }}
                    className="mt-0.5 rounded border-slate-300 text-slate-900"
                  />
                  <div className="text-xs">
                    <p className="font-bold text-slate-900">
                      Nội dung có tài trợ (Branded content)
                    </p>
                    <p className="text-[11px] text-slate-500">
                      Bạn được trả thù lao để quảng bá hàng hóa/dịch vụ bên thứ ba (nhãn &ldquo;Paid partnership&rdquo;).
                    </p>
                  </div>
                </label>

                {ttState.brandContentToggle && (
                  <p className="text-[11px] font-semibold text-amber-800 flex items-center gap-1.5">
                    <ShieldAlert className="w-3.5 h-3.5 text-amber-600 shrink-0" />
                    Nội dung có tài trợ không được để chế độ Chỉ mình tôi (SELF_ONLY).
                  </p>
                )}

                {!ttState.brandOrganicToggle && !ttState.brandContentToggle && (
                  <p className="text-[11px] font-bold text-rose-600">
                    * Vui lòng tích chọn ít nhất 1 trong 2 mục khai báo thương mại ở trên để tiếp tục đăng.
                  </p>
                )}
              </div>
            )}
          </div>

          {/* E.5 AI-generated Content Label (is_aigc) */}
          <div className="flex items-center justify-between gap-3 rounded-xl border border-slate-200 bg-slate-50/70 px-3.5 py-2.5">
            <div>
              <p className="text-xs font-bold text-slate-900 inline-flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-violet-600" />
                Gắn nhãn nội dung do AI tạo ra (`is_aigc`)
              </p>
              <p className="text-[11px] text-slate-500">
                Bật khi hình ảnh, âm thanh hoặc cảnh quay chính trong bài được tạo bởi AI.
              </p>
            </div>
            <Switch
              checked={ttState.isAigc}
              disabled={working}
              onChange={(val) =>
                onTtStateChange((prev) => ({ ...prev, isAigc: val }))
              }
            />
          </div>

          {/* E.6 Legal Consent & Processing Time Notice */}
          <div className="rounded-xl border border-slate-200 bg-slate-50 p-3 text-[11px] text-slate-600 space-y-1.5 leading-relaxed">
            <p className="font-semibold text-slate-800">
              {ttState.commercialDisclosure && ttState.brandContentToggle
                ? "Bằng việc đăng bài, bạn đồng ý với Chính sách nội dung thương hiệu (Branded Content Policy) và Xác nhận sử dụng âm nhạc (Music Usage Confirmation) của TikTok."
                : "Bằng việc đăng bài, bạn đồng ý với Xác nhận sử dụng âm nhạc (Music Usage Confirmation) của TikTok."}
            </p>
            <p className="text-slate-500">
              ⏳ Sau khi gửi, TikTok có thể mất vài phút để xử lý và kiểm tra bản quyền trước khi bài đăng hiển thị chính thức trên kênh.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

/* ============================================================================
 * RIGHT COLUMN: NATIVE 9:16 VERTICAL TIKTOK PHONE SCREEN PREVIEW
 * ========================================================================== */
export function TikTokPhonePreviewCard({
  attachmentMode,
  ttState,
  photoTitle,
  textBody,
  images,
  video,
  videoPreviewSrc,
  creatorInfo,
  selectedAccount,
}: {
  attachmentMode: SocialAttachmentMode;
  ttState: TikTokFormState;
  photoTitle: string;
  textBody: string;
  images: EditableSocialMediaItem[];
  video: EditableVideoItem | null;
  videoPreviewSrc: string | null;
  creatorInfo: TikTokCreatorInfoData | null;
  selectedAccount: SocialAccount | undefined;
}) {
  const [activeSlide, setActiveSlide] = useState(0);
  const previewVideoRef = useRef<HTMLVideoElement | null>(null);

  useEffect(() => {
    if (images.length === 0) {
      setActiveSlide(0);
    } else if (activeSlide >= images.length) {
      setActiveSlide(images.length - 1);
    }
  }, [images.length, activeSlide]);

  // Jump preview to chosen cover photo when user changes photoCoverIndex
  useEffect(() => {
    if (attachmentMode === "images" && images.length > 0) {
      const clamped = Math.max(0, Math.min(images.length - 1, ttState.photoCoverIndex));
      setActiveSlide(clamped);
    }
  }, [ttState.photoCoverIndex, attachmentMode, images.length]);

  // Seek preview video frame when user adjusts video_cover_timestamp_ms slider
  useEffect(() => {
    const el = previewVideoRef.current;
    if (!el || attachmentMode !== "video") return;
    if (el.paused && Number.isFinite(ttState.videoCoverSec) && ttState.videoCoverSec >= 0) {
      try {
        el.currentTime = ttState.videoCoverSec;
      } catch {
        // ignore before metadata loaded
      }
    }
  }, [ttState.videoCoverSec, attachmentMode]);

  const handleText =
    creatorInfo?.creator_username ||
    (selectedAccount?.display_name
      ? selectedAccount.display_name.toLowerCase().replace(/\s+/g, "_")
      : "titkul_creator");

  const musicLabel = ttState.musicSoundId
    ? `${ttState.selectedMusicTitle || "Nhạc Thương Mại TikTok"} - ${
        ttState.selectedMusicArtist || "CML"
      }`
    : attachmentMode === "images" && ttState.autoAddMusic
    ? "Nhạc xu hướng tự động TikTok"
    : `Âm thanh gốc - @${handleText}`;

  const currentImage = images[activeSlide];
  const safeCoverIdx =
    images.length > 0
      ? Math.max(0, Math.min(images.length - 1, ttState.photoCoverIndex))
      : 0;

  return (
    <div
      className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs space-y-3"
      data-testid="tiktok-phone-preview"
    >
      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-extrabold text-slate-900">
            Xem trước màn hình TikTok 9:16
          </h3>
          <p className="text-[11px] text-slate-500">
            Mô phỏng giao diện dọc thực tế trên điện thoại
          </p>
        </div>
        <Badge tone={ttState.postMode === "DIRECT_POST" ? "blue" : "amber"}>
          {ttState.postMode === "DIRECT_POST" ? "DIRECT_POST" : "Hộp thư nháp"}
        </Badge>
      </div>

      {/* 9:16 Smartphone Bezel */}
      <div className="mx-auto w-full max-w-[300px] rounded-[2.25rem] border-[7px] border-slate-900 bg-slate-950 shadow-xl overflow-hidden relative aspect-[9/16] select-none">
        {/* Top TikTok Feed Tabs */}
        <div className="absolute top-0 inset-x-0 z-20 bg-gradient-to-b from-black/70 via-black/30 to-transparent pt-3 pb-5 px-4 flex items-center justify-center gap-4 text-[11px] font-bold text-white/80 pointer-events-none">
          <span>Đang theo dõi</span>
          <span className="text-white font-extrabold border-b-2 border-white pb-0.5">
            Dành cho bạn
          </span>
        </div>

        {/* Media Stage */}
        <div className="absolute inset-0 flex items-center justify-center bg-slate-950 overflow-hidden">
          {attachmentMode === "video" ? (
            video && videoPreviewSrc ? (
              <div className="relative w-full h-full flex items-center justify-center">
                {ttState.reshapeVideoMode === "9:16_pad_blur" && (
                  <video
                    src={videoPreviewSrc}
                    muted
                    playsInline
                    className="absolute inset-0 w-full h-full object-cover blur-xl opacity-55 scale-110 pointer-events-none"
                  />
                )}
                <video
                  ref={previewVideoRef}
                  key={videoPreviewSrc}
                  src={videoPreviewSrc}
                  controls
                  playsInline
                  preload="metadata"
                  className={`relative z-10 w-full h-full ${
                    ttState.reshapeVideoMode === "9:16_crop"
                      ? "object-cover"
                      : "object-contain"
                  }`}
                />
              </div>
            ) : (
              <div className="text-center px-6 space-y-2 text-slate-400">
                <Film className="w-10 h-10 mx-auto text-[#25F4EE]/80" />
                <p className="text-xs font-bold text-white">Chưa chọn tệp Video</p>
                <p className="text-[11px] leading-relaxed">
                  Tải lên 1 video (.mp4 / .mov / .webm) ở cột trái để xem thử khung dọc 9:16.
                </p>
              </div>
            )
          ) : images.length > 0 && currentImage ? (
            <div className="relative w-full h-full flex items-center justify-center">
              {ttState.reshapeImageMode.endsWith("_pad_blur") && (
                <div className="absolute inset-0 scale-110 blur-xl opacity-55 pointer-events-none">
                  <AuthenticatedImage
                    bucket={currentImage.bucket}
                    filename={currentImage.filename}
                    spec="360x640x1"
                    className="w-full h-full object-cover"
                  />
                </div>
              )}
              <div className="relative z-10 w-full h-full flex items-center justify-center">
                <AuthenticatedImage
                  bucket={currentImage.bucket}
                  filename={currentImage.filename}
                  spec="540x960x2"
                  className={`w-full h-full ${
                    ttState.reshapeImageMode.endsWith("_crop")
                      ? "object-cover"
                      : "object-contain"
                  }`}
                />
              </div>

              {/* Photo Slide Counter & Cover Indicator */}
              <div className="absolute top-11 right-3 z-20 flex items-center gap-1.5">
                {activeSlide === safeCoverIdx && (
                  <span className="rounded-full bg-[#FE2C55] px-2 py-0.5 text-[10px] font-extrabold text-white shadow">
                    ★ Ảnh bìa
                  </span>
                )}
                <span className="rounded-full bg-black/65 px-2.5 py-0.5 text-[10px] font-bold text-white">
                  {activeSlide + 1}/{images.length}
                </span>
              </div>

              {/* Carousel Left / Right Controls */}
              {images.length > 1 && (
                <>
                  <button
                    type="button"
                    aria-label="Ảnh trước"
                    onClick={() =>
                      setActiveSlide((s) => (s - 1 + images.length) % images.length)
                    }
                    className="absolute left-2 top-1/2 -translate-y-1/2 z-20 rounded-full bg-black/55 p-1.5 text-white hover:bg-black/80"
                  >
                    <ChevronLeft className="w-4 h-4" />
                  </button>
                  <button
                    type="button"
                    aria-label="Ảnh tiếp theo"
                    onClick={() => setActiveSlide((s) => (s + 1) % images.length)}
                    className="absolute right-12 top-1/2 -translate-y-1/2 z-20 rounded-full bg-black/55 p-1.5 text-white hover:bg-black/80"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </>
              )}
            </div>
          ) : (
            <div className="text-center px-6 space-y-2 text-slate-400">
              <Images className="w-10 h-10 mx-auto text-[#FE2C55]/85" />
              <p className="text-xs font-bold text-white">Chưa chọn bộ Ảnh trượt</p>
              <p className="text-[11px] leading-relaxed">
                Kéo thả từ 1 đến 35 ảnh ở cột trái để lướt xem trước từng trang ảnh TikTok.
              </p>
            </div>
          )}
        </div>

        {/* Right Side Action Rail */}
        <div className="absolute right-2.5 bottom-16 z-20 flex flex-col items-center gap-3.5 text-white pointer-events-none">
          <div className="h-9 w-9 rounded-full border-2 border-white bg-gradient-to-br from-[#25F4EE] to-[#FE2C55] flex items-center justify-center text-[11px] font-black text-slate-950 shadow">
            TT
          </div>
          <div className="flex flex-col items-center">
            <Heart className="w-6 h-6 fill-white/90 text-white drop-shadow" />
            <span className="text-[9px] font-bold mt-0.5">Tim</span>
          </div>
          <div
            className={`flex flex-col items-center ${
              !ttState.allowComment && ttState.postMode === "DIRECT_POST"
                ? "opacity-35"
                : ""
            }`}
          >
            <MessageCircle className="w-6 h-6 fill-white/90 text-white drop-shadow" />
            <span className="text-[9px] font-bold mt-0.5">
              {!ttState.allowComment && ttState.postMode === "DIRECT_POST"
                ? "Tắt"
                : "Bình luận"}
            </span>
          </div>
          <div className="flex flex-col items-center">
            <Bookmark className="w-6 h-6 fill-white/90 text-white drop-shadow" />
            <span className="text-[9px] font-bold mt-0.5">Lưu</span>
          </div>
          <div className="flex flex-col items-center">
            <Share2 className="w-6 h-6 text-white drop-shadow" />
            <span className="text-[9px] font-bold mt-0.5">Chia sẻ</span>
          </div>
          <div className="h-8 w-8 rounded-full border-4 border-slate-800 bg-gradient-to-tr from-slate-900 via-rose-500 to-cyan-400 flex items-center justify-center shadow">
            <Disc3 className="w-3.5 h-3.5 text-white" />
          </div>
        </div>

        {/* Bottom Caption, Disclosure Tags & Music Ticker Overlay */}
        <div className="absolute bottom-0 inset-x-0 z-20 bg-gradient-to-t from-black/90 via-black/55 to-transparent pt-8 pb-3.5 pl-3.5 pr-14 text-white pointer-events-none space-y-1">
          {/* Disclosure & AIGC Pills */}
          <div className="flex flex-wrap items-center gap-1">
            {ttState.commercialDisclosure && ttState.brandContentToggle && (
              <span className="rounded bg-white/20 backdrop-blur-xs px-1.5 py-0.5 text-[9px] font-bold">
                Paid partnership
              </span>
            )}
            {ttState.commercialDisclosure &&
              ttState.brandOrganicToggle &&
              !ttState.brandContentToggle && (
                <span className="rounded bg-white/20 backdrop-blur-xs px-1.5 py-0.5 text-[9px] font-bold">
                  Promotional content
                </span>
              )}
            {ttState.isAigc && (
              <span className="rounded bg-violet-500/40 backdrop-blur-xs px-1.5 py-0.5 text-[9px] font-bold">
                AI-generated
              </span>
            )}
          </div>

          <p className="text-xs font-extrabold truncate">@{handleText}</p>

          {attachmentMode === "images" && photoTitle.trim() && (
            <p className="text-[11px] font-extrabold text-white line-clamp-1">
              {photoTitle.trim()}
            </p>
          )}

          <p className="text-[11px] text-white/90 line-clamp-2 leading-snug break-words">
            {textBody.trim() ||
              (attachmentMode === "video"
                ? "Caption & #hashtag video sẽ hiển thị tại đây..."
                : "Mô tả bộ ảnh trượt & #hashtag sẽ hiển thị tại đây...")}
          </p>

          {/* Carousel Dots */}
          {attachmentMode === "images" && images.length > 1 && (
            <div className="flex items-center justify-center gap-1 pt-0.5">
              {images.slice(0, 8).map((_, idx) => (
                <span
                  key={idx}
                  className={`h-1.5 rounded-full transition-all ${
                    idx === activeSlide % 8 ? "w-3 bg-[#FE2C55]" : "w-1.5 bg-white/45"
                  }`}
                />
              ))}
              {images.length > 8 && (
                <span className="text-[9px] text-white/70">+{images.length - 8}</span>
              )}
            </div>
          )}

          <div className="flex items-center gap-1.5 text-[10px] text-white/85 pt-0.5">
            <Music2 className="w-3 h-3 shrink-0 text-[#25F4EE]" />
            <span className="truncate">{musicLabel}</span>
          </div>
        </div>
      </div>
    </div>
  );
}

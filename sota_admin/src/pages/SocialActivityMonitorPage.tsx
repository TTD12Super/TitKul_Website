import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { apiFetch } from "../lib/api";
import { useApp } from "../context/AppContext";
import { PlatformBrandLogo } from "../components/SocialBrandIcons";
import {
  BarChart3,
  TrendingUp,
  RefreshCw,
  Users,
  Heart,
  Eye,
  MessageCircle,
  Share2,
  ExternalLink,
  Search,
  AlertTriangle,
  CheckCircle2,
  Link2Off,
  Calendar,
  Sparkles,
  Info,
  X,
  ArrowRight,
} from "lucide-react";

type MonitoredPlatform = "zalo_oa" | "facebook_page" | "tiktok";
type PlatformFilter = "all" | MonitoredPlatform;
type ChartStyle = "bar" | "line";
type DailyMode = "publish_date" | "snapshot";
type MetricKey = "engagements" | "reactions" | "views" | "comments_shares";
type PostSortKey = "engagements" | "reactions" | "views" | "shares" | "newest";
type GranularityOption = "auto" | "day" | "week" | "month";
type EffectiveGranularity = "day" | "week" | "month";
type PresetKey = "7d" | "14d" | "30d" | "90d" | "180d" | "365d" | "all" | "custom";

interface ReactionsBreakdown {
  like: number;
  love: number;
  haha: number;
  wow: number;
  sad: number;
  angry: number;
}

interface MonitorAccountSummary {
  account_id: number;
  platform: MonitoredPlatform;
  display_name: string;
  status: string;
  followers: number;
  fans_or_likes: number;
  talking_about: number;
  posts_count: number;
  all_posts_count?: number;
  granted_scopes?: string[];
  missing_scopes?: string[];
}

interface PlatformActivitySummary {
  platform: MonitoredPlatform;
  connected: boolean;
  status: string;
  account_count: number;
  display_name: string | null;
  followers: number;
  fans_or_likes: number;
  talking_about: number;
  posts_count: number;
  all_posts_count?: number;
  views: number;
  engagements: number;
  reactions: number;
  comments: number;
  shares: number;
  reactions_breakdown: ReactionsBreakdown;
  missing_scopes?: string[];
  accounts?: MonitorAccountSummary[];
  notes: string[];
  error: string | null;
}

interface DailyPublishBucket {
  date: string;
  end_date?: string;
  label: string;
  full_label?: string;
  posts_count: number;
  views: number;
  engagements: number;
  reactions: number;
  comments: number;
  shares: number;
  reactions_breakdown: ReactionsBreakdown;
  by_platform?: Record<
    MonitoredPlatform,
    { posts_count: number; views: number; engagements: number; reactions: number }
  >;
}

interface DailySnapshotBucket {
  date: string;
  end_date?: string;
  label: string;
  full_label?: string;
  has_snapshot: boolean;
  views: number;
  reactions: number;
  comments: number;
  shares: number;
  engagements: number;
  followers_delta: number;
  cumulative_views: number;
  cumulative_reactions: number;
  cumulative_engagements: number;
  reactions_breakdown: ReactionsBreakdown;
}

interface ActivityPostItem {
  platform: MonitoredPlatform;
  account_id: number;
  account_name: string;
  external_post_id: string;
  post_type: string;
  status: string;
  title: string;
  thumb_url: string | null;
  external_url: string | null;
  created_at: string | null;
  publish_date: string | null;
  views: number;
  reactions: number;
  comments: number;
  shares: number;
  engagements: number;
  reactions_breakdown: ReactionsBreakdown;
}

interface ActivityMonitorResponse {
  generated_at: string;
  timezone: string;
  today_vn?: string;
  start_date?: string;
  end_date?: string;
  start_date_vn?: string;
  end_date_vn?: string;
  days: number;
  requested_granularity?: string;
  effective_granularity?: EffectiveGranularity;
  earliest_post_date?: string | null;
  latest_post_date?: string | null;
  platform_filter: PlatformFilter;
  snapshot_days_recorded: number;
  totals: {
    followers: number;
    fans_or_likes: number;
    talking_about: number;
    posts_count: number;
    all_posts_count?: number;
    views: number;
    engagements: number;
    reactions: number;
    comments: number;
    shares: number;
    reactions_breakdown: ReactionsBreakdown;
  };
  platforms: PlatformActivitySummary[];
  accounts?: MonitorAccountSummary[];
  daily_by_publish_date: DailyPublishBucket[];
  daily_by_snapshot: DailySnapshotBucket[];
  posts: ActivityPostItem[];
}

const PLATFORM_META: Record<
  MonitoredPlatform,
  { label: string; shortLabel: string; accent: string; barFill: string }
> = {
  zalo_oa: {
    label: "Zalo OA",
    shortLabel: "Zalo OA",
    accent: "#0068FF",
    barFill: "#0284C7",
  },
  facebook_page: {
    label: "Facebook Fanpage",
    shortLabel: "Facebook",
    accent: "#1877F2",
    barFill: "#2563EB",
  },
  tiktok: {
    label: "TikTok",
    shortLabel: "TikTok",
    accent: "#0F172A",
    barFill: "#EC4899",
  },
};

const EMOTION_META: Array<{
  key: keyof ReactionsBreakdown;
  emoji: string;
  label: string;
  bgBar: string;
  badgeCls: string;
}> = [
  {
    key: "like",
    emoji: "👍",
    label: "Thích",
    bgBar: "bg-blue-600",
    badgeCls: "bg-blue-50 text-blue-700 border-blue-200",
  },
  {
    key: "love",
    emoji: "❤️",
    label: "Yêu thích",
    bgBar: "bg-rose-500",
    badgeCls: "bg-rose-50 text-rose-700 border-rose-200",
  },
  {
    key: "haha",
    emoji: "😆",
    label: "Haha",
    bgBar: "bg-amber-400",
    badgeCls: "bg-amber-50 text-amber-800 border-amber-200",
  },
  {
    key: "wow",
    emoji: "😮",
    label: "Wow",
    bgBar: "bg-orange-400",
    badgeCls: "bg-orange-50 text-orange-800 border-orange-200",
  },
  {
    key: "sad",
    emoji: "😢",
    label: "Buồn",
    bgBar: "bg-sky-500",
    badgeCls: "bg-sky-50 text-sky-700 border-sky-200",
  },
  {
    key: "angry",
    emoji: "😡",
    label: "Phẫn nộ",
    bgBar: "bg-red-600",
    badgeCls: "bg-red-50 text-red-700 border-red-200",
  },
];

const METRIC_OPTIONS: Array<{
  key: MetricKey;
  label: string;
  color: string;
}> = [
  { key: "engagements", label: "Tổng tương tác", color: "#0284C7" },
  { key: "reactions", label: "Thả cảm xúc", color: "#E11D48" },
  { key: "views", label: "Lượt xem", color: "#0D9488" },
  { key: "comments_shares", label: "Bình luận & Chia sẻ", color: "#7C3AED" },
];

const PRESET_RANGES: Array<{ key: Exclude<PresetKey, "all" | "custom">; label: string; days: number }> = [
  { key: "7d", label: "7 ngày", days: 7 },
  { key: "14d", label: "14 ngày", days: 14 },
  { key: "30d", label: "30 ngày", days: 30 },
  { key: "90d", label: "90 ngày", days: 90 },
  { key: "180d", label: "6 tháng", days: 180 },
  { key: "365d", label: "1 năm", days: 365 },
];

function getTodayVnIso(): string {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: "Asia/Ho_Chi_Minh",
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const y = parts.find((p) => p.type === "year")?.value || "2026";
  const m = parts.find((p) => p.type === "month")?.value || "01";
  const d = parts.find((p) => p.type === "day")?.value || "01";
  return `${y}-${m}-${d}`;
}

function shiftIsoDate(isoDate: string, deltaDays: number): string {
  const [y, m, d] = isoDate.split("-").map(Number);
  const utcMs = Date.UTC(y, (m || 1) - 1, d || 1) + deltaDays * 86_400_000;
  const dt = new Date(utcMs);
  const yy = dt.getUTCFullYear();
  const mm = String(dt.getUTCMonth() + 1).padStart(2, "0");
  const dd = String(dt.getUTCDate()).padStart(2, "0");
  return `${yy}-${mm}-${dd}`;
}

function isoToDmy(iso: string | null | undefined): string {
  if (!iso || !/^\d{4}-\d{2}-\d{2}$/.test(iso)) return "";
  const [y, m, d] = iso.split("-");
  return `${d}/${m}/${y}`;
}

function parseDmyOrIsoToIso(raw: string): string | null {
  const clean = raw.trim();
  if (!clean) return null;

  let day = 0;
  let month = 0;
  let year = 0;

  const dmyMatch = /^(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})$/.exec(clean);
  const isoMatch = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(clean);
  if (dmyMatch) {
    day = Number(dmyMatch[1]);
    month = Number(dmyMatch[2]);
    year = Number(dmyMatch[3]);
  } else if (isoMatch) {
    year = Number(isoMatch[1]);
    month = Number(isoMatch[2]);
    day = Number(isoMatch[3]);
  } else {
    return null;
  }

  if (year < 2000 || year > 2100 || month < 1 || month > 12 || day < 1 || day > 31) {
    return null;
  }
  const check = new Date(Date.UTC(year, month - 1, day));
  if (
    check.getUTCFullYear() !== year ||
    check.getUTCMonth() !== month - 1 ||
    check.getUTCDate() !== day
  ) {
    return null;
  }
  return `${year}-${String(month).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

function autoMaskDmyInput(raw: string): string {
  // Keep digits and slashes; if user types pure digits like 01102026 -> 01/10/2026
  const digitsOnly = raw.replace(/\D/g, "");
  if (!raw.includes("/") && !raw.includes("-") && !raw.includes(".")) {
    if (digitsOnly.length <= 2) return digitsOnly;
    if (digitsOnly.length <= 4) return `${digitsOnly.slice(0, 2)}/${digitsOnly.slice(2)}`;
    return `${digitsOnly.slice(0, 2)}/${digitsOnly.slice(2, 4)}/${digitsOnly.slice(4, 8)}`;
  }
  return raw.slice(0, 10);
}

function VnDatePickerInput({
  label,
  isoValue,
  textValue,
  onTextChange,
  onIsoPicked,
  onEnter,
  testId,
}: {
  label: string;
  isoValue: string;
  textValue: string;
  onTextChange: (nextText: string) => void;
  onIsoPicked: (nextIso: string) => void;
  onEnter?: () => void;
  testId: string;
}) {
  const nativeDateRef = useRef<HTMLInputElement | null>(null);

  const openCalendarPopup = () => {
    const el = nativeDateRef.current;
    if (!el) return;
    const pickerEl = el as HTMLInputElement & { showPicker?: () => void };
    if (typeof pickerEl.showPicker === "function") {
      try {
        pickerEl.showPicker();
        return;
      } catch {
        // Fallback to focus/click
      }
    }
    el.focus();
    el.click();
  };

  return (
    <div className="inline-flex items-center gap-1.5">
      <span className="text-xs font-bold text-slate-600 whitespace-nowrap">
        {label}
      </span>
      <div className="relative inline-flex items-center">
        <input
          type="text"
          inputMode="numeric"
          data-testid={testId}
          value={textValue}
          placeholder="dd/mm/yyyy"
          aria-label={`${label} (ngày/tháng/năm)`}
          onChange={(e) => onTextChange(autoMaskDmyInput(e.target.value))}
          onKeyDown={(e) => {
            if (e.key === "Enter" && onEnter) {
              e.preventDefault();
              onEnter();
            }
          }}
          className="w-[126px] rounded-xl border border-slate-200 bg-white py-1.5 pl-3 pr-8 text-xs font-bold text-slate-800 placeholder:font-normal placeholder:text-slate-400 focus:border-[#0284C7] focus:ring-2 focus:ring-sky-500/20 focus:outline-none"
        />
        <button
          type="button"
          onClick={openCalendarPopup}
          title="Mở lịch chọn ngày/tháng/năm"
          aria-label={`Mở lịch ${label}`}
          className="absolute right-1.5 inline-flex h-6 w-6 items-center justify-center rounded-lg text-slate-400 hover:bg-sky-50 hover:text-[#0284C7] transition"
        >
          <Calendar className="h-3.5 w-3.5" />
        </button>
        <input
          ref={nativeDateRef}
          type="date"
          tabIndex={-1}
          aria-hidden="true"
          value={isoValue}
          onChange={(e) => {
            if (e.target.value) {
              onIsoPicked(e.target.value);
            }
          }}
          className="pointer-events-none absolute right-0 bottom-0 h-0 w-0 opacity-0"
        />
      </div>
    </div>
  );
}

function formatNumber(n: number | null | undefined): string {
  return new Intl.NumberFormat("vi-VN").format(Math.max(0, Number(n || 0)));
}

function formatCompact(n: number): string {
  if (n >= 1_000_000) return `${(n / 1_000_000).toFixed(1)}M`;
  if (n >= 10_000) return `${(n / 1_000).toFixed(1)}K`;
  return formatNumber(n);
}

function formatRatePercent(numerator: number, denominator: number): string {
  const num = Number(numerator || 0);
  const den = Number(denominator || 0);
  if (!Number.isFinite(num) || !Number.isFinite(den) || den <= 0) {
    return "0.00%";
  }
  return `${((Math.max(0, num) / den) * 100).toFixed(2)}%`;
}

function formatVnDateTime(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleString("vi-VN", {
    timeZone: "Asia/Ho_Chi_Minh",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
}

function getMetricValue(
  item: { engagements: number; reactions: number; views: number; comments: number; shares: number },
  metric: MetricKey
): number {
  switch (metric) {
    case "engagements":
      return item.engagements;
    case "reactions":
      return item.reactions;
    case "views":
      return item.views;
    case "comments_shares":
      return item.comments + item.shares;
  }
}

function computeNiceAxisMax(rawMax: number): number {
  if (rawMax <= 4) return 4;
  if (rawMax <= 10) return Math.ceil(rawMax / 2) * 2;
  const magnitude = Math.pow(10, Math.floor(Math.log10(rawMax)));
  const normalized = rawMax / magnitude;
  if (normalized <= 1.2) return 1.2 * magnitude;
  if (normalized <= 1.6) return 1.6 * magnitude;
  if (normalized <= 2) return 2 * magnitude;
  if (normalized <= 3) return 3 * magnitude;
  if (normalized <= 4) return 4 * magnitude;
  if (normalized <= 5) return 5 * magnitude;
  if (normalized <= 8) return 8 * magnitude;
  return 10 * magnitude;
}

const GRANULARITY_LABELS: Record<EffectiveGranularity, string> = {
  day: "từng ngày",
  week: "từng tuần",
  month: "từng tháng",
};

export function SocialActivityMonitorPage() {
  const { toast } = useApp();

  const initialEndIso = useMemo(() => getTodayVnIso(), []);
  const initialStartIso = useMemo(() => shiftIsoDate(initialEndIso, -29), [initialEndIso]);

  // Applied date range (sent to API)
  const [appliedStartIso, setAppliedStartIso] = useState<string>(initialStartIso);
  const [appliedEndIso, setAppliedEndIso] = useState<string>(initialEndIso);
  const [activePreset, setActivePreset] = useState<PresetKey>("30d");

  // Draft dd/mm/yyyy inputs in the date picker bar
  const [draftStartText, setDraftStartText] = useState<string>(() => isoToDmy(initialStartIso));
  const [draftEndText, setDraftEndText] = useState<string>(() => isoToDmy(initialEndIso));

  const [granularity, setGranularity] = useState<GranularityOption>("auto");
  const [platformFilter, setPlatformFilter] = useState<PlatformFilter>("all");
  const [chartStyle, setChartStyle] = useState<ChartStyle>("bar");
  const [dailyMode, setDailyMode] = useState<DailyMode>("publish_date");
  const [metric, setMetric] = useState<MetricKey>("engagements");
  const [postChartLimit, setPostChartLimit] = useState<number>(12);
  const [postSort, setPostSort] = useState<PostSortKey>("engagements");
  const [searchQuery, setSearchQuery] = useState<string>("");

  const [data, setData] = useState<ActivityMonitorResponse | null>(null);
  const [loading, setLoading] = useState<boolean>(true);
  const [refreshing, setRefreshing] = useState<boolean>(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  const [activeDayIndex, setActiveDayIndex] = useState<number | null>(null);
  const [selectedPostKey, setSelectedPostKey] = useState<string | null>(null);

  const selectPresetRange = useCallback(
    (preset: Exclude<PresetKey, "custom">, daysCount?: number) => {
      const todayIso = data?.today_vn || getTodayVnIso();
      if (preset === "all") {
        const earliest = data?.earliest_post_date || shiftIsoDate(todayIso, -364);
        setAppliedStartIso(earliest);
        setAppliedEndIso(todayIso);
        setDraftStartText(isoToDmy(earliest));
        setDraftEndText(isoToDmy(todayIso));
        setActivePreset("all");
        return;
      }
      const span = Math.max(1, daysCount || 30);
      const nextStart = shiftIsoDate(todayIso, -(span - 1));
      setAppliedStartIso(nextStart);
      setAppliedEndIso(todayIso);
      setDraftStartText(isoToDmy(nextStart));
      setDraftEndText(isoToDmy(todayIso));
      setActivePreset(preset);
    },
    [data?.today_vn, data?.earliest_post_date]
  );

  const handleApplyCustomDateRange = useCallback(() => {
    const parsedStart = parseDmyOrIsoToIso(draftStartText);
    if (!parsedStart) {
      toast.error("Ngày bắt đầu không hợp lệ. Vui lòng nhập đúng định dạng ngày/tháng/năm (ví dụ: 01/10/2026).");
      return;
    }
    const parsedEnd = parseDmyOrIsoToIso(draftEndText);
    if (!parsedEnd) {
      toast.error("Ngày kết thúc không hợp lệ. Vui lòng nhập đúng định dạng ngày/tháng/năm (ví dụ: 29/12/2026).");
      return;
    }
    if (parsedStart > parsedEnd) {
      toast.error(`Ngày bắt đầu (${isoToDmy(parsedStart)}) không được lớn hơn ngày kết thúc (${isoToDmy(parsedEnd)}).`);
      return;
    }
    setDraftStartText(isoToDmy(parsedStart));
    setDraftEndText(isoToDmy(parsedEnd));
    setAppliedStartIso(parsedStart);
    setAppliedEndIso(parsedEnd);
    setActivePreset("custom");
  }, [draftStartText, draftEndText, toast]);

  const fetchMonitorData = useCallback(
    async (opts?: { forceRefresh?: boolean }) => {
      const force = Boolean(opts?.forceRefresh);
      if (force) {
        setRefreshing(true);
      } else {
        setLoading(true);
      }
      setLoadError(null);
      try {
        const query = new URLSearchParams({
          start_date: appliedStartIso,
          end_date: appliedEndIso,
          granularity,
          platform: platformFilter,
          refresh: force ? "true" : "false",
        });
        const res = await apiFetch<ActivityMonitorResponse>(
          `/api/admin/social/activity-monitor?${query.toString()}`
        );
        setData(res);
        setActiveDayIndex(null);
        if (force) {
          toast.success("Đã cập nhật toàn bộ lịch sử tương tác mới nhất từ các nền tảng.");
        }
      } catch (err) {
        const msg =
          err instanceof Error
            ? err.message
            : "Không tải được dữ liệu giám sát hoạt động mạng xã hội.";
        setLoadError(msg);
        if (force) toast.error(msg);
      } finally {
        setLoading(false);
        setRefreshing(false);
      }
    },
    [appliedStartIso, appliedEndIso, granularity, platformFilter, toast]
  );

  useEffect(() => {
    void fetchMonitorData({ forceRefresh: false });
  }, [fetchMonitorData]);

  const effectiveGranularity: EffectiveGranularity =
    data?.effective_granularity || "day";

  const dailySeries = useMemo(() => {
    if (!data) return [];
    if (dailyMode === "publish_date") {
      return data.daily_by_publish_date.map((d) => ({
        date: d.date,
        label: d.label,
        fullLabel: d.full_label || isoToDmy(d.date) || d.label,
        postsCount: d.posts_count,
        views: d.views,
        engagements: d.engagements,
        reactions: d.reactions,
        comments: d.comments,
        shares: d.shares,
        reactionsBreakdown: d.reactions_breakdown,
        hasData: d.posts_count > 0 || d.engagements > 0 || d.views > 0,
      }));
    }
    return data.daily_by_snapshot.map((d) => ({
      date: d.date,
      label: d.label,
      fullLabel: d.full_label || isoToDmy(d.date) || d.label,
      postsCount: 0,
      views: d.views,
      engagements: d.engagements,
      reactions: d.reactions,
      comments: d.comments,
      shares: d.shares,
      reactionsBreakdown: d.reactions_breakdown,
      hasData: d.has_snapshot,
    }));
  }, [data, dailyMode]);

  const activeMetricMeta = useMemo(
    () => METRIC_OPTIONS.find((m) => m.key === metric) || METRIC_OPTIONS[0],
    [metric]
  );

  const dailyAxisMax = useMemo(() => {
    const rawMax = dailySeries.reduce(
      (acc, d) => Math.max(acc, getMetricValue(d, metric)),
      0
    );
    return computeNiceAxisMax(rawMax);
  }, [dailySeries, metric]);

  const inspectedDay = useMemo(() => {
    if (!dailySeries.length) return null;
    if (activeDayIndex !== null && dailySeries[activeDayIndex]) {
      return dailySeries[activeDayIndex];
    }
    for (let i = dailySeries.length - 1; i >= 0; i -= 1) {
      if (getMetricValue(dailySeries[i], metric) > 0 || dailySeries[i].postsCount > 0) {
        return dailySeries[i];
      }
    }
    return dailySeries[dailySeries.length - 1];
  }, [dailySeries, activeDayIndex, metric]);

  const sortedPosts = useMemo(() => {
    const list = data?.posts ? [...data.posts] : [];
    const q = searchQuery.trim().toLowerCase();
    const filtered = q
      ? list.filter(
          (p) =>
            p.title.toLowerCase().includes(q) ||
            p.external_post_id.toLowerCase().includes(q) ||
            p.account_name.toLowerCase().includes(q)
        )
      : list;

    filtered.sort((a, b) => {
      switch (postSort) {
        case "engagements":
          return b.engagements - a.engagements || b.views - a.views;
        case "reactions":
          return b.reactions - a.reactions || b.engagements - a.engagements;
        case "views":
          return b.views - a.views || b.engagements - a.engagements;
        case "shares":
          return b.shares - a.shares || b.engagements - a.engagements;
        case "newest":
        default:
          return (b.created_at || "").localeCompare(a.created_at || "");
      }
    });
    return filtered;
  }, [data?.posts, searchQuery, postSort]);

  const chartPosts = useMemo(() => {
    const base = data?.posts ? [...data.posts] : [];
    base.sort((a, b) => {
      const diff = getMetricValue(b, metric) - getMetricValue(a, metric);
      if (diff !== 0) return diff;
      return b.engagements - a.engagements || b.views - a.views;
    });
    return postChartLimit >= 999 ? base : base.slice(0, postChartLimit);
  }, [data?.posts, metric, postChartLimit]);

  const postChartAxisMax = useMemo(() => {
    const rawMax = chartPosts.reduce(
      (acc, p) => Math.max(acc, getMetricValue(p, metric)),
      0
    );
    return computeNiceAxisMax(rawMax);
  }, [chartPosts, metric]);

  const selectedPost = useMemo(() => {
    if (!selectedPostKey || !data?.posts) return null;
    return (
      data.posts.find(
        (p) => `${p.platform}:${p.external_post_id}` === selectedPostKey
      ) || null
    );
  }, [selectedPostKey, data?.posts]);

  const emotionTargetBreakdown: ReactionsBreakdown = useMemo(() => {
    if (selectedPost) return selectedPost.reactions_breakdown;
    return (
      data?.totals.reactions_breakdown || {
        like: 0,
        love: 0,
        haha: 0,
        wow: 0,
        sad: 0,
        angry: 0,
      }
    );
  }, [selectedPost, data?.totals.reactions_breakdown]);

  const emotionTotalSum = useMemo(
    () =>
      EMOTION_META.reduce(
        (sum, em) => sum + Math.max(0, emotionTargetBreakdown[em.key] || 0),
        0
      ),
    [emotionTargetBreakdown]
  );

  const tiktokOverview = useMemo(() => {
    const summary =
      data?.platforms.find((p) => p.platform === "tiktok") || null;
    const rawAccounts = (data?.accounts || summary?.accounts || []).filter(
      (a) => a.platform === "tiktok"
    );
    const connected = Boolean(
      summary?.connected ||
        rawAccounts.some(
          (a) => a.status === "connected" || a.status === "degraded"
        )
    );
    const hasAnyAccountRow =
      rawAccounts.length > 0 || (summary?.account_count || 0) > 0;
    const displayName =
      rawAccounts
        .map((a) => a.display_name)
        .filter(Boolean)
        .join(", ") ||
      summary?.display_name ||
      null;
    const followers =
      rawAccounts.length > 0
        ? rawAccounts.reduce((s, a) => s + Math.max(0, a.followers || 0), 0)
        : Math.max(0, summary?.followers || 0);
    const channelTotalLikes =
      rawAccounts.length > 0
        ? rawAccounts.reduce((s, a) => s + Math.max(0, a.fans_or_likes || 0), 0)
        : Math.max(0, summary?.fans_or_likes || 0);
    const publicPostsTotal =
      rawAccounts.length > 0
        ? rawAccounts.reduce(
            (s, a) => s + Math.max(0, a.all_posts_count ?? a.posts_count ?? 0),
            0
          )
        : Math.max(0, summary?.all_posts_count ?? summary?.posts_count ?? 0);

    const missingScopeSet = new Set<string>();
    for (const acc of rawAccounts) {
      for (const sc of acc.missing_scopes || []) {
        if (sc) missingScopeSet.add(sc);
      }
      if (acc.granted_scopes && acc.granted_scopes.length > 0) {
        if (!acc.granted_scopes.includes("user.info.stats")) {
          missingScopeSet.add("user.info.stats");
        }
        if (!acc.granted_scopes.includes("video.list")) {
          missingScopeSet.add("video.list");
        }
      }
    }
    for (const sc of summary?.missing_scopes || []) {
      if (sc) missingScopeSet.add(sc);
    }
    for (const note of summary?.notes || []) {
      if (note.includes("user.info.stats")) {
        missingScopeSet.add("user.info.stats");
      }
      if (note.includes("video.list")) {
        missingScopeSet.add("video.list");
      }
    }

    const focusSource =
      selectedPost && selectedPost.platform === "tiktok"
        ? {
            likes: Math.max(0, selectedPost.reactions || 0),
            engagements: Math.max(0, selectedPost.engagements || 0),
            views: Math.max(0, selectedPost.views || 0),
            comments: Math.max(0, selectedPost.comments || 0),
            shares: Math.max(0, selectedPost.shares || 0),
          }
        : {
            likes: Math.max(0, data?.totals.reactions || 0),
            engagements: Math.max(0, data?.totals.engagements || 0),
            views: Math.max(0, data?.totals.views || 0),
            comments: Math.max(0, data?.totals.comments || 0),
            shares: Math.max(0, data?.totals.shares || 0),
          };

    const heartSharePct =
      focusSource.engagements > 0
        ? Math.round((focusSource.likes / focusSource.engagements) * 1000) / 10
        : focusSource.likes > 0
          ? 100
          : 0;

    return {
      connected,
      hasAnyAccountRow,
      displayName,
      accountCount: rawAccounts.length || summary?.account_count || 0,
      followers,
      channelTotalLikes,
      publicPostsTotal,
      missingScopes: Array.from(missingScopeSet),
      accountError: summary?.error || null,
      periodHeartRateText: formatRatePercent(
        data?.totals.reactions || 0,
        data?.totals.views || 0
      ),
      focus: {
        ...focusSource,
        heartSharePct,
        engagementRateText: formatRatePercent(
          focusSource.engagements,
          focusSource.views
        ),
        heartRateText: formatRatePercent(focusSource.likes, focusSource.views),
      },
    };
  }, [data, selectedPost]);

  // Dynamic SVG width when viewing > 60 daily bars so every column remains crisp and scrollable
  const svgW = Math.max(880, dailySeries.length * 14 + 64);
  const svgH = 274;
  const padL = 48;
  const padR = 20;
  const padT = 22;
  const padB = 44;
  const plotW = svgW - padL - padR;
  const plotH = svgH - padT - padB;

  const yTicks = [0, 0.25, 0.5, 0.75, 1].map((ratio) =>
    Math.round(dailyAxisMax * ratio)
  );

  const labelStride = useMemo(() => {
    const slotPx = plotW / Math.max(1, dailySeries.length);
    const minLabelPx = effectiveGranularity === "month" ? 58 : 48;
    return Math.max(1, Math.ceil(minLabelPx / Math.max(1, slotPx)));
  }, [plotW, dailySeries.length, effectiveGranularity]);

  const resolvedActiveDayIdx = useMemo(() => {
    if (!dailySeries.length) return -1;
    if (activeDayIndex !== null && dailySeries[activeDayIndex]) return activeDayIndex;
    if (!inspectedDay) return -1;
    return dailySeries.findIndex((item) => item.date === inspectedDay.date);
  }, [dailySeries, activeDayIndex, inspectedDay]);

  const shouldRenderDayXLabel = useCallback(
    (idx: number, total: number) => {
      const minGap = labelStride > 1 ? Math.max(2, Math.floor(labelStride * 0.8)) : 1;
      if (idx === resolvedActiveDayIdx) return true;
      if (
        resolvedActiveDayIdx >= 0 &&
        Math.abs(idx - resolvedActiveDayIdx) < minGap
      ) {
        return false;
      }
      if (idx === total - 1) return true;
      return idx % labelStride === 0 && total - 1 - idx >= minGap;
    },
    [labelStride, resolvedActiveDayIdx]
  );

  const draftStartValidIso = parseDmyOrIsoToIso(draftStartText);
  const draftEndValidIso = parseDmyOrIsoToIso(draftEndText);
  const hasUnappliedDateDraft =
    draftStartText.trim() !== isoToDmy(appliedStartIso) ||
    draftEndText.trim() !== isoToDmy(appliedEndIso);

  return (
    <div className="space-y-6 pb-10">
      {/* Top Header & Custom Date Range Filter (Từ ngày/tháng/năm X -> Đến ngày/tháng/năm Y) */}
      <div className="rounded-2xl border border-sky-100 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-4 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3.5">
            <div className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-[#0284C7] to-[#38BDF8] text-white shadow-sm">
              <BarChart3 className="h-6 w-6" />
            </div>
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h1 className="text-xl font-extrabold tracking-tight text-slate-900">
                  Giám sát hoạt động MXH
                </h1>
                <span className="rounded-full bg-sky-50 px-2.5 py-0.5 text-xs font-bold text-[#0284C7] border border-sky-200">
                  {isoToDmy(appliedStartIso)} → {isoToDmy(appliedEndIso)}
                </span>
              </div>
              <p className="mt-0.5 text-sm text-slate-600">
                Chọn khoảng ngày/tháng/năm bất kỳ để xem biểu đồ tương tác, thả cảm xúc và hiệu quả từng bài viết.
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <button
              type="button"
              onClick={() => void fetchMonitorData({ forceRefresh: true })}
              disabled={refreshing || loading}
              className="inline-flex items-center gap-2 rounded-xl bg-[#0284C7] px-4 py-2 text-xs font-bold text-white shadow-xs hover:bg-[#0369A1] disabled:opacity-60 transition"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${refreshing ? "animate-spin" : ""}`}
              />
              {refreshing ? "Đang đồng bộ..." : "Làm mới số liệu"}
            </button>
          </div>
        </div>

        {/* Date Range X -> Y Selector Bar */}
        <div className="mt-4 flex flex-col gap-3 rounded-2xl border border-sky-100 bg-sky-50/45 p-3.5 xl:flex-row xl:items-center xl:justify-between">
          {/* Custom dd/mm/yyyy X -> Y inputs */}
          <div className="flex flex-wrap items-center gap-2">
            <VnDatePickerInput
              label="Từ ngày"
              testId="monitor-start-date-input"
              isoValue={draftStartValidIso || appliedStartIso}
              textValue={draftStartText}
              onTextChange={(txt) => setDraftStartText(txt)}
              onIsoPicked={(iso) => {
                setDraftStartText(isoToDmy(iso));
                if (iso <= (draftEndValidIso || appliedEndIso)) {
                  setAppliedStartIso(iso);
                  if (draftEndValidIso) setAppliedEndIso(draftEndValidIso);
                  setActivePreset("custom");
                }
              }}
              onEnter={handleApplyCustomDateRange}
            />

            <ArrowRight className="h-3.5 w-3.5 text-slate-400 shrink-0" />

            <VnDatePickerInput
              label="Đến ngày"
              testId="monitor-end-date-input"
              isoValue={draftEndValidIso || appliedEndIso}
              textValue={draftEndText}
              onTextChange={(txt) => setDraftEndText(txt)}
              onIsoPicked={(iso) => {
                setDraftEndText(isoToDmy(iso));
                if ((draftStartValidIso || appliedStartIso) <= iso) {
                  if (draftStartValidIso) setAppliedStartIso(draftStartValidIso);
                  setAppliedEndIso(iso);
                  setActivePreset("custom");
                }
              }}
              onEnter={handleApplyCustomDateRange}
            />

            <button
              type="button"
              data-testid="apply-date-range-btn"
              onClick={handleApplyCustomDateRange}
              className={`inline-flex items-center gap-1.5 rounded-xl px-3.5 py-1.5 text-xs font-extrabold transition shadow-2xs ${
                hasUnappliedDateDraft
                  ? "bg-[#0284C7] text-white hover:bg-[#0369A1]"
                  : "bg-white text-[#0284C7] border border-sky-200 hover:bg-sky-50"
              }`}
            >
              Xem biểu đồ
            </button>
          </div>

          {/* Quick Range Presets */}
          <div className="flex flex-wrap items-center gap-1.5" role="group" aria-label="Mốc thời gian nhanh">
            <span className="mr-1 text-[11px] font-bold text-slate-500">
              Chọn nhanh:
            </span>
            {PRESET_RANGES.map((pr) => (
              <button
                key={pr.key}
                type="button"
                onClick={() => selectPresetRange(pr.key, pr.days)}
                className={`rounded-lg px-2.5 py-1 text-xs font-bold transition ${
                  activePreset === pr.key
                    ? "bg-[#0284C7] text-white shadow-2xs"
                    : "bg-white text-slate-600 border border-slate-200 hover:border-sky-300 hover:text-[#0284C7]"
                }`}
              >
                {pr.label}
              </button>
            ))}
            <button
              type="button"
              data-testid="preset-all-history-btn"
              onClick={() => selectPresetRange("all")}
              className={`rounded-lg px-2.5 py-1 text-xs font-bold transition ${
                activePreset === "all"
                  ? "bg-[#0284C7] text-white shadow-2xs"
                  : "bg-white text-slate-700 border border-slate-200 hover:border-sky-300 hover:text-[#0284C7]"
              }`}
            >
              Toàn bộ lịch sử
            </button>
          </div>
        </div>

        {/* Platform Filter Tabs */}
        <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => {
                setPlatformFilter("all");
                setSelectedPostKey(null);
              }}
              className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-2 text-xs font-bold transition ${
                platformFilter === "all"
                  ? "border-[#0284C7] bg-sky-50 text-[#0284C7] shadow-2xs"
                  : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              <Sparkles className="h-3.5 w-3.5" />
              Tất cả 3 nền tảng
            </button>

            {(["zalo_oa", "facebook_page", "tiktok"] as MonitoredPlatform[]).map(
              (plat) => {
                const active = platformFilter === plat;
                const pSummary = data?.platforms.find((p) => p.platform === plat);
                return (
                  <button
                    key={plat}
                    type="button"
                    onClick={() => {
                      setPlatformFilter(plat);
                      setSelectedPostKey(null);
                    }}
                    className={`inline-flex items-center gap-2 rounded-xl border px-3.5 py-1.5 text-xs font-bold transition ${
                      active
                        ? "border-[#0284C7] bg-sky-50 text-[#0284C7] shadow-2xs"
                        : "border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
                    }`}
                  >
                    <PlatformBrandLogo platform={plat} size={22} />
                    <span>{PLATFORM_META[plat].label}</span>
                    {pSummary && (
                      <span
                        className={`rounded-full px-1.5 py-0.5 text-[10px] font-extrabold ${
                          pSummary.connected
                            ? "bg-emerald-100 text-emerald-700"
                            : "bg-slate-100 text-slate-500"
                        }`}
                      >
                        {pSummary.connected
                          ? `${pSummary.posts_count}/${pSummary.all_posts_count ?? pSummary.posts_count} bài`
                          : "Chưa kết nối"}
                      </span>
                    )}
                  </button>
                );
              }
            )}
          </div>

          <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500">
            {data?.earliest_post_date && (
              <span>
                Dữ liệu lưu trữ từ:{" "}
                <strong className="text-slate-700">
                  {isoToDmy(data.earliest_post_date)}
                </strong>
              </span>
            )}
            {data?.generated_at && (
              <span>
                Cập nhật:{" "}
                <strong className="text-slate-700">
                  {formatVnDateTime(data.generated_at)}
                </strong>
              </span>
            )}
          </div>
        </div>
      </div>

      {/* Error State */}
      {loadError && (
        <div className="flex items-center justify-between gap-3 rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          <div className="flex items-center gap-2.5">
            <AlertTriangle className="h-5 w-5 shrink-0 text-rose-600" />
            <span>{loadError}</span>
          </div>
          <button
            type="button"
            onClick={() => void fetchMonitorData({ forceRefresh: true })}
            className="rounded-lg bg-rose-600 px-3 py-1.5 text-xs font-bold text-white hover:bg-rose-700"
          >
            Thử lại
          </button>
        </div>
      )}

      {/* Top 4 KPI Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Người theo dõi / Quan tâm
            </span>
            <div className="rounded-xl bg-sky-50 p-2 text-[#0284C7]">
              <Users className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-black text-slate-900">
              {loading && !data ? "…" : formatNumber(data?.totals.followers)}
            </span>
            {(data?.totals.talking_about || 0) > 0 && (
              <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-bold text-emerald-700 border border-emerald-200">
                +{formatNumber(data?.totals.talking_about)} đang nhắc tới
              </span>
            )}
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Tổng hợp tài khoản hiện tại trên các kênh đang lọc
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Tổng tương tác trong giai đoạn
            </span>
            <div className="rounded-xl bg-indigo-50 p-2 text-indigo-600">
              <TrendingUp className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-black text-slate-900">
              {loading && !data ? "…" : formatNumber(data?.totals.engagements)}
            </span>
            <span className="text-xs font-semibold text-slate-500">
              trên {formatNumber(data?.totals.posts_count)} bài (tổng {formatNumber(data?.totals.all_posts_count ?? data?.totals.posts_count)} bài)
            </span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            Cảm xúc ({formatNumber(data?.totals.reactions)}) + Bình luận ({formatNumber(data?.totals.comments)}) + Chia sẻ ({formatNumber(data?.totals.shares)})
          </p>
        </div>

        <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              {platformFilter === "tiktok" ? "Tổng thả tim TikTok" : "Tổng thả cảm xúc"}
            </span>
            <div className="rounded-xl bg-rose-50 p-2 text-rose-600">
              <Heart className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-black text-slate-900">
              {loading && !data ? "…" : formatNumber(data?.totals.reactions)}
            </span>
          </div>
          {platformFilter === "tiktok" ? (
            <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
              <span className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-bold text-rose-700">
                <span>❤️</span>
                <span>{formatNumber(data?.totals.reactions)} Tim</span>
              </span>
              <span className="text-[11px] text-slate-500">
                • Tỷ lệ Tim/Xem:{" "}
                <strong className="text-slate-700">
                  {tiktokOverview.periodHeartRateText}
                </strong>
              </span>
            </div>
          ) : (
            <div className="mt-1.5 flex flex-wrap items-center gap-1.5 text-xs">
              {EMOTION_META.map((em) => {
                const cnt = data?.totals.reactions_breakdown?.[em.key] || 0;
                return (
                  <span
                    key={em.key}
                    title={`${em.label}: ${formatNumber(cnt)}`}
                    className={`inline-flex items-center gap-0.5 rounded-md border px-1.5 py-0.5 text-[11px] font-bold ${
                      cnt > 0
                        ? em.badgeCls
                        : "border-slate-100 bg-slate-50 text-slate-400"
                    }`}
                  >
                    <span>{em.emoji}</span>
                    <span>{formatNumber(cnt)}</span>
                  </span>
                );
              })}
            </div>
          )}
        </div>

        <div className="rounded-2xl border border-slate-200/80 bg-white p-4 shadow-2xs">
          <div className="flex items-center justify-between">
            <span className="text-xs font-bold uppercase tracking-wider text-slate-500">
              Lượt xem &amp; Lan tỏa
            </span>
            <div className="rounded-xl bg-teal-50 p-2 text-teal-600">
              <Eye className="h-4 w-4" />
            </div>
          </div>
          <div className="mt-2 flex items-baseline gap-2">
            <span className="text-2xl font-black text-slate-900">
              {loading && !data ? "…" : formatNumber(data?.totals.views)}
            </span>
            <span className="text-xs font-semibold text-slate-500">lượt xem</span>
          </div>
          <p className="mt-1 text-xs text-slate-500">
            {formatNumber(data?.totals.comments)} bình luận • {formatNumber(data?.totals.shares)} lượt chia sẻ
          </p>
        </div>
      </div>

      {/* 3 Platform Status & Channel Breakdown Cards */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        {(data?.platforms || []).map((p) => {
          const meta = PLATFORM_META[p.platform];
          const isSelected = platformFilter === p.platform;
          return (
            <div
              key={p.platform}
              className={`rounded-2xl border bg-white p-4 shadow-2xs transition ${
                isSelected
                  ? "border-[#0284C7] ring-2 ring-sky-500/20"
                  : "border-slate-200/80 hover:border-sky-200"
              }`}
            >
              <div className="flex items-start justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <PlatformBrandLogo platform={p.platform} size={40} />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <h2 className="text-sm font-extrabold text-slate-900 truncate">
                        {meta.label}
                      </h2>
                    </div>
                    <p className="text-xs text-slate-500 truncate">
                      {p.display_name || "Chưa liên kết tài khoản"}
                    </p>
                  </div>
                </div>

                {p.status === "connected" ? (
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-bold text-emerald-700 border border-emerald-200">
                    <CheckCircle2 className="h-3 w-3" />
                    Đang kết nối
                  </span>
                ) : p.status === "degraded" ? (
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-bold text-amber-800 border border-amber-200">
                    <AlertTriangle className="h-3 w-3" />
                    Bản chụp gần nhất
                  </span>
                ) : (
                  <span className="inline-flex shrink-0 items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-bold text-slate-600">
                    <Link2Off className="h-3 w-3" />
                    Chưa kết nối
                  </span>
                )}
              </div>

              {p.connected ? (
                <>
                  <div className="mt-4 grid grid-cols-4 gap-2 rounded-xl bg-slate-50/90 p-2.5 text-center">
                    <div>
                      <div className="text-[11px] font-semibold text-slate-500">
                        Theo dõi
                      </div>
                      <div className="mt-0.5 text-sm font-extrabold text-slate-900">
                        {formatNumber(p.followers)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] font-semibold text-slate-500">
                        Lượt xem
                      </div>
                      <div className="mt-0.5 text-sm font-extrabold text-slate-900">
                        {formatNumber(p.views)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] font-semibold text-slate-500">
                        Cảm xúc
                      </div>
                      <div className="mt-0.5 text-sm font-extrabold text-rose-600">
                        {formatNumber(p.reactions)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[11px] font-semibold text-slate-500">
                        BL / Chia sẻ
                      </div>
                      <div className="mt-0.5 text-sm font-extrabold text-[#0284C7]">
                        {formatNumber(p.comments + p.shares)}
                      </div>
                    </div>
                  </div>

                  {p.error && (
                    <div className="mt-2.5 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-1.5 text-[11px] text-amber-800">
                      {p.error}
                    </div>
                  )}

                  {p.notes?.[0] && (
                    <p className="mt-2.5 flex items-start gap-1.5 text-[11px] leading-relaxed text-slate-500">
                      <Info className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
                      <span>{p.notes[0]}</span>
                    </p>
                  )}
                </>
              ) : (
                <div className="mt-4 flex items-center justify-between rounded-xl border border-dashed border-slate-200 bg-slate-50/60 px-3 py-3">
                  <span className="text-xs text-slate-500">
                    Kết nối OAuth / Token để tự động đồng bộ tương tác {meta.label}.
                  </span>
                  <Link
                    to="/social/config"
                    className="shrink-0 rounded-lg bg-[#0284C7] px-3 py-1.5 text-xs font-bold text-white hover:bg-[#0369A1]"
                  >
                    Kết nối ngay
                  </Link>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* SECTION 1: TIME-RANGE CHART (Default Vertical Column Bar Chart + 1-click Line Chart Toggle) */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <Calendar className="h-4 w-4 text-[#0284C7]" />
              <h2 className="text-base font-extrabold text-slate-900">
                Biểu đồ tương tác &amp; cảm xúc ({isoToDmy(appliedStartIso)} → {isoToDmy(appliedEndIso)})
              </h2>
              <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-bold text-slate-600">
                {data?.days || 0} ngày • Nhóm theo {GRANULARITY_LABELS[effectiveGranularity]}
              </span>
            </div>
            <p className="mt-0.5 text-xs text-slate-500">
              {dailyMode === "publish_date"
                ? `Tổng hợp tương tác và lượt xem của các bài đăng xuất bản trong giai đoạn ${isoToDmy(appliedStartIso)} – ${isoToDmy(appliedEndIso)} (UTC+7).`
                : `Biến động tăng thêm thực tế từ kho bản chụp tự động (${data?.snapshot_days_recorded || 0} ngày có bản chụp trong giai đoạn này).`}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {/* Time axis granularity selector */}
            <select
              value={granularity}
              onChange={(e) => setGranularity(e.target.value as GranularityOption)}
              aria-label="Đơn vị chia cột thời gian"
              className="rounded-xl border border-slate-200 bg-slate-50 px-2.5 py-1.5 text-xs font-bold text-slate-700 focus:border-[#0284C7] focus:bg-white focus:outline-none"
            >
              <option value="auto">Chia cột: Tự động ({GRANULARITY_LABELS[effectiveGranularity]})</option>
              <option value="day">Chia cột: Từng ngày</option>
              <option value="week">Chia cột: Từng tuần</option>
              <option value="month">Chia cột: Từng tháng</option>
            </select>

            {/* Daily aggregation mode toggle */}
            <div
              className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-1"
              role="group"
              aria-label="Chế độ gom nhóm theo ngày"
            >
              <button
                type="button"
                onClick={() => setDailyMode("publish_date")}
                className={`rounded-lg px-2.5 py-1.5 text-xs font-bold transition ${
                  dailyMode === "publish_date"
                    ? "bg-white text-[#0284C7] shadow-2xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Theo ngày đăng bài
              </button>
              <button
                type="button"
                onClick={() => setDailyMode("snapshot")}
                className={`rounded-lg px-2.5 py-1.5 text-xs font-bold transition ${
                  dailyMode === "snapshot"
                    ? "bg-white text-[#0284C7] shadow-2xs"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                Biến động mỗi ngày
              </button>
            </div>

            {/* Metric selector */}
            <div
              className="inline-flex flex-wrap rounded-xl border border-slate-200 bg-slate-50 p-1"
              role="group"
              aria-label="Chỉ số biểu đồ ngày"
            >
              {METRIC_OPTIONS.map((mOpt) => (
                <button
                  key={mOpt.key}
                  type="button"
                  onClick={() => setMetric(mOpt.key)}
                  className={`rounded-lg px-2.5 py-1.5 text-xs font-bold transition ${
                    metric === mOpt.key
                      ? "bg-[#0284C7] text-white shadow-2xs"
                      : "text-slate-600 hover:text-slate-900"
                  }`}
                >
                  {mOpt.label}
                </button>
              ))}
            </div>

            {/* Chart Style Toggle: Vertical Bar (Default) vs Line Chart */}
            <div
              className="inline-flex rounded-xl border border-sky-200 bg-sky-50/70 p-1"
              role="group"
              aria-label="Kiểu biểu đồ theo ngày"
            >
              <button
                type="button"
                data-testid="daily-chart-style-bar"
                onClick={() => setChartStyle("bar")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                  chartStyle === "bar"
                    ? "bg-[#0284C7] text-white shadow-2xs"
                    : "text-slate-700 hover:text-[#0284C7]"
                }`}
              >
                <BarChart3 className="h-3.5 w-3.5" />
                Cột thẳng đứng
              </button>
              <button
                type="button"
                data-testid="daily-chart-style-line"
                onClick={() => setChartStyle("line")}
                className={`inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-bold transition ${
                  chartStyle === "line"
                    ? "bg-[#0284C7] text-white shadow-2xs"
                    : "text-slate-700 hover:text-[#0284C7]"
                }`}
              >
                <TrendingUp className="h-3.5 w-3.5" />
                Biểu đồ đường
              </button>
            </div>
          </div>
        </div>

        {/* SVG Chart Canvas */}
        <div className="mt-5">
          <div className="w-full overflow-x-auto pb-1">
            <svg
              viewBox={`0 0 ${svgW} ${svgH}`}
              style={{ minWidth: `${Math.min(svgW, 680)}px`, width: svgW > 880 ? `${svgW}px` : "100%" }}
              className="h-[275px] select-none"
              role="img"
              aria-label={`Biểu đồ ${chartStyle === "bar" ? "cột thẳng đứng" : "đường"} ${activeMetricMeta.label} theo ngày`}
            >
              <defs>
                <linearGradient id="sotaBarGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={activeMetricMeta.color} stopOpacity="0.96" />
                  <stop offset="100%" stopColor={activeMetricMeta.color} stopOpacity="0.68" />
                </linearGradient>
                <linearGradient id="sotaLineAreaGrad" x1="0" y1="0" x2="0" y2="1">
                  <stop offset="0%" stopColor={activeMetricMeta.color} stopOpacity="0.26" />
                  <stop offset="100%" stopColor={activeMetricMeta.color} stopOpacity="0.02" />
                </linearGradient>
              </defs>

              {/* Horizontal Gridlines & Y-Axis Labels */}
              {yTicks.map((tickVal, idx) => {
                const y = padT + plotH - (tickVal / dailyAxisMax) * plotH;
                return (
                  <g key={`ytick-${idx}`}>
                    <line
                      x1={padL}
                      y1={y}
                      x2={svgW - padR}
                      y2={y}
                      stroke={idx === 0 ? "#CBD5E1" : "#F1F5F9"}
                      strokeWidth={idx === 0 ? 1.4 : 1}
                    />
                    <text
                      x={padL - 8}
                      y={y + 4}
                      textAnchor="end"
                      fontSize="11"
                      fontWeight="600"
                      fill="#64748B"
                    >
                      {formatCompact(tickVal)}
                    </text>
                  </g>
                );
              })}

              {/* VERTICAL BAR CHART MODE (DEFAULT) */}
              {chartStyle === "bar" &&
                dailySeries.map((d, idx) => {
                  const n = Math.max(1, dailySeries.length);
                  const slotW = plotW / n;
                  const barW = Math.max(6, Math.min(32, slotW * 0.62));
                  const val = getMetricValue(d, metric);
                  const barH = val > 0 ? Math.max(4, (val / dailyAxisMax) * plotH) : 0;
                  const x = padL + idx * slotW + (slotW - barW) / 2;
                  const y = padT + plotH - barH;
                  const isActive = idx === resolvedActiveDayIdx;

                  return (
                    <g
                      key={d.date}
                      className="cursor-pointer"
                      onMouseEnter={() => setActiveDayIndex(idx)}
                      onClick={() => setActiveDayIndex(idx)}
                    >
                      <rect
                        x={padL + idx * slotW}
                        y={padT}
                        width={slotW}
                        height={plotH}
                        fill={isActive ? "#F0F9FF" : "transparent"}
                        rx={4}
                      />
                      {barH === 0 && (
                        <rect
                          x={x}
                          y={padT + plotH - 2}
                          width={barW}
                          height={2}
                          rx={1}
                          fill="#E2E8F0"
                        />
                      )}
                      {barH > 0 && (
                        <rect
                          x={x}
                          y={y}
                          width={barW}
                          height={barH}
                          rx={Math.min(5, barW / 3)}
                          fill="url(#sotaBarGrad)"
                          stroke={isActive ? "#0369A1" : "none"}
                          strokeWidth={isActive ? 1.5 : 0}
                        />
                      )}
                      {val > 0 && (slotW >= 22 || isActive) && (
                        <text
                          x={x + barW / 2}
                          y={Math.max(13, y - 5)}
                          textAnchor="middle"
                          fontSize="10.5"
                          fontWeight="800"
                          fill="#0F172A"
                        >
                          {formatCompact(val)}
                        </text>
                      )}
                      {shouldRenderDayXLabel(idx, n) && (
                        <text
                          x={x + barW / 2}
                          y={padT + plotH + 18}
                          textAnchor="middle"
                          fontSize="10.5"
                          fontWeight={isActive ? "800" : "600"}
                          fill={isActive ? "#0284C7" : "#64748B"}
                        >
                          {d.label}
                        </text>
                      )}
                    </g>
                  );
                })}

              {/* STRAIGHT LINE CHART MODE */}
              {chartStyle === "line" &&
                dailySeries.length > 0 &&
                (() => {
                  const n = dailySeries.length;
                  const coords = dailySeries.map((d, idx) => {
                    const slotW = plotW / Math.max(1, n);
                    const cx = padL + idx * slotW + slotW / 2;
                    const val = getMetricValue(d, metric);
                    const cy = padT + plotH - (val / dailyAxisMax) * plotH;
                    return { cx, cy, val, d, idx, slotW };
                  });
                  const polylinePoints = coords
                    .map((c) => `${c.cx},${c.cy}`)
                    .join(" ");
                  const areaPath =
                    coords.length > 1
                      ? `M ${coords[0].cx} ${padT + plotH} ` +
                        coords.map((c) => `L ${c.cx} ${c.cy}`).join(" ") +
                        ` L ${coords[coords.length - 1].cx} ${padT + plotH} Z`
                      : "";

                  return (
                    <g>
                      {areaPath && (
                        <path d={areaPath} fill="url(#sotaLineAreaGrad)" />
                      )}
                      <polyline
                        fill="none"
                        stroke={activeMetricMeta.color}
                        strokeWidth="2.6"
                        strokeLinejoin="round"
                        strokeLinecap="round"
                        points={polylinePoints}
                      />
                      {coords.map(({ cx, cy, val, d, idx, slotW }) => {
                        const isActive = idx === resolvedActiveDayIdx;
                        return (
                          <g
                            key={d.date}
                            className="cursor-pointer"
                            onMouseEnter={() => setActiveDayIndex(idx)}
                            onClick={() => setActiveDayIndex(idx)}
                          >
                            <rect
                              x={padL + idx * slotW}
                              y={padT}
                              width={slotW}
                              height={plotH}
                              fill="transparent"
                            />
                            {isActive && (
                              <line
                                x1={cx}
                                y1={padT}
                                x2={cx}
                                y2={padT + plotH}
                                stroke="#BAE6FD"
                                strokeDasharray="3 3"
                                strokeWidth="1.5"
                              />
                            )}
                            <circle
                              cx={cx}
                              cy={cy}
                              r={isActive ? 5.5 : val > 0 ? 4 : 2.6}
                              fill={
                                val > 0 || isActive
                                  ? activeMetricMeta.color
                                  : "#CBD5E1"
                              }
                              stroke="#FFFFFF"
                              strokeWidth="2"
                            />
                            {val > 0 && (slotW >= 22 || isActive) && (
                              <text
                                x={cx}
                                y={Math.max(13, cy - 8)}
                                textAnchor="middle"
                                fontSize="10.5"
                                fontWeight="800"
                                fill="#0F172A"
                              >
                                {formatCompact(val)}
                              </text>
                            )}
                            {shouldRenderDayXLabel(idx, n) && (
                              <text
                                x={cx}
                                y={padT + plotH + 18}
                                textAnchor="middle"
                                fontSize="10.5"
                                fontWeight={isActive ? "800" : "600"}
                                fill={isActive ? "#0284C7" : "#64748B"}
                              >
                                {d.label}
                              </text>
                            )}
                          </g>
                        );
                      })}
                    </g>
                  );
                })()}
            </svg>
          </div>

          {/* Active / Hovered Day Breakdown Strip */}
          {inspectedDay && (
            <div className="mt-2 flex flex-wrap items-center justify-between gap-3 rounded-xl border border-sky-100 bg-sky-50/50 px-4 py-2.5 text-xs">
              <div className="flex flex-wrap items-center gap-3">
                <span className="font-extrabold text-slate-900">
                  {inspectedDay.fullLabel}
                </span>
                {dailyMode === "publish_date" && (
                  <span className="rounded-md bg-white px-2 py-0.5 font-bold text-[#0284C7] border border-sky-200">
                    {inspectedDay.postsCount} bài đăng
                  </span>
                )}
                <span className="text-slate-700">
                  Tổng tương tác:{" "}
                  <strong>{formatNumber(inspectedDay.engagements)}</strong>
                </span>
                <span className="text-slate-700">
                  Cảm xúc:{" "}
                  <strong className="text-rose-600">
                    {formatNumber(inspectedDay.reactions)}
                  </strong>
                </span>
                <span className="text-slate-700">
                  Bình luận:{" "}
                  <strong>{formatNumber(inspectedDay.comments)}</strong>
                </span>
                <span className="text-slate-700">
                  Chia sẻ: <strong>{formatNumber(inspectedDay.shares)}</strong>
                </span>
                <span className="text-slate-700">
                  Lượt xem:{" "}
                  <strong className="text-teal-700">
                    {formatNumber(inspectedDay.views)}
                  </strong>
                </span>
              </div>

              {platformFilter === "tiktok" ? (
                <div className="flex flex-wrap items-center gap-1.5">
                  <span className="inline-flex items-center gap-1 rounded-md border border-rose-200 bg-white px-2 py-0.5 text-[11px] font-bold text-rose-700">
                    <span>❤️</span>
                    <span>{formatNumber(inspectedDay.reactions)} Tim</span>
                  </span>
                </div>
              ) : (
                <div className="flex flex-wrap items-center gap-1.5">
                  {EMOTION_META.map((em) => {
                    const v = inspectedDay.reactionsBreakdown?.[em.key] || 0;
                    return (
                      <span
                        key={em.key}
                        className={`inline-flex items-center gap-0.5 rounded-md border px-1.5 py-0.5 text-[11px] font-bold ${
                          v > 0
                            ? "border-sky-200 bg-white text-slate-800"
                            : "border-transparent text-slate-400"
                        }`}
                      >
                        <span>{em.emoji}</span>
                        <span>{formatNumber(v)}</span>
                      </span>
                    );
                  })}
                </div>
              )}
            </div>
          )}
        </div>
      </div>

      {/* SECTION 2: PER-POST VERTICAL COLUMN CHART + 6-EMOTION REACTION BREAKDOWN */}
      <div className="grid grid-cols-1 gap-6 xl:grid-cols-12">
        <div className="xl:col-span-8 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <h2 className="text-base font-extrabold text-slate-900">
                Biểu đồ theo từng bài viết ({chartPosts.length}/{data?.posts.length || 0} bài trong khoảng ngày)
              </h2>
              <p className="text-xs text-slate-500">
                So sánh <strong>{activeMetricMeta.label.toLowerCase()}</strong> giữa từng bài viết từ{" "}
                <strong>{isoToDmy(appliedStartIso)}</strong> đến{" "}
                <strong>{isoToDmy(appliedEndIso)}</strong> —{" "}
                {platformFilter === "tiktok"
                  ? "bấm vào cột bất kỳ để xem ❤️ Tim & tỷ lệ tương tác của bài đó."
                  : "bấm vào cột bất kỳ để tách riêng 6 cảm xúc."}
              </p>
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <div className="inline-flex rounded-xl border border-slate-200 bg-slate-50 p-0.5 text-[11px] font-bold">
                {[
                  { val: 12, lbl: "Top 12" },
                  { val: 25, lbl: "Top 25" },
                  { val: 50, lbl: "Top 50" },
                  { val: 999, lbl: "Tất cả" },
                ].map((opt) => (
                  <button
                    key={opt.val}
                    type="button"
                    onClick={() => setPostChartLimit(opt.val)}
                    className={`rounded-lg px-2 py-1 transition ${
                      postChartLimit === opt.val
                        ? "bg-[#0284C7] text-white"
                        : "text-slate-600 hover:text-slate-900"
                    }`}
                  >
                    {opt.lbl}
                  </button>
                ))}
              </div>

              {selectedPost && (
                <button
                  type="button"
                  onClick={() => setSelectedPostKey(null)}
                  className="inline-flex items-center gap-1 rounded-lg border border-sky-200 bg-sky-50 px-2.5 py-1 text-xs font-bold text-[#0284C7] hover:bg-sky-100"
                >
                  <X className="h-3.5 w-3.5" />
                  Bỏ chọn bài
                </button>
              )}
            </div>
          </div>

          {chartPosts.length === 0 ? (
            <div className="mt-6 flex h-56 flex-col items-center justify-center rounded-xl border border-dashed border-slate-200 bg-slate-50/60 p-6 text-center">
              <BarChart3 className="h-8 w-8 text-slate-300" />
              <p className="mt-2 text-sm font-bold text-slate-700">
                Không có bài đăng nào trong khoảng {isoToDmy(appliedStartIso)} → {isoToDmy(appliedEndIso)}
              </p>
              <p className="mt-1 text-xs text-slate-500">
                Hãy mở rộng khoảng ngày hoặc bấm &ldquo;Toàn bộ lịch sử&rdquo; ở thanh chọn ngày phía trên.
              </p>
            </div>
          ) : (
            <div className="mt-5 overflow-x-auto pb-2">
              <div
                style={{
                  minWidth:
                    chartPosts.length > 14
                      ? `${chartPosts.length * 56}px`
                      : "100%",
                }}
              >
                <div
                  className="grid items-end gap-2.5 pt-6 pb-2 px-2 border-b border-slate-200 min-h-[230px]"
                  style={{
                    gridTemplateColumns: `repeat(${Math.max(1, chartPosts.length)}, minmax(0, 1fr))`,
                  }}
                  data-testid="per-post-vertical-chart"
                >
                  {chartPosts.map((post, idx) => {
                    const pKey = `${post.platform}:${post.external_post_id}`;
                    const isSelected = selectedPostKey === pKey;
                    const val = getMetricValue(post, metric);
                    const heightPct =
                      val > 0
                        ? Math.max(6, Math.round((val / postChartAxisMax) * 100))
                        : 2;
                    const pMeta = PLATFORM_META[post.platform];
                    const rxTooltipLabel =
                      post.platform === "tiktok"
                        ? `❤️ Tim: ${formatNumber(post.reactions)}`
                        : `Cảm xúc: ${post.reactions}`;

                    return (
                      <button
                        key={pKey}
                        type="button"
                        onClick={() =>
                          setSelectedPostKey((prev) =>
                            prev === pKey ? null : pKey
                          )
                        }
                        title={`${pMeta.label} (${isoToDmy(post.publish_date) || "—"}) • ${post.title}\nTổng tương tác: ${post.engagements} | ${rxTooltipLabel} | Bình luận: ${post.comments} | Chia sẻ: ${post.shares} | Lượt xem: ${post.views}`}
                        className={`group flex flex-col items-center justify-end h-[190px] rounded-xl px-1 pt-2 transition focus:outline-none ${
                          isSelected
                            ? "bg-sky-50 ring-2 ring-[#0284C7]"
                            : "hover:bg-slate-50"
                        }`}
                      >
                        <span className="mb-1 text-[11px] font-extrabold text-slate-800">
                          {formatCompact(val)}
                        </span>
                        <div className="flex w-full flex-1 items-end justify-center">
                          <div
                            className="w-full max-w-[34px] rounded-t-lg transition-all duration-300"
                            style={{
                              height: `${heightPct}%`,
                              backgroundColor:
                                val > 0 ? pMeta.barFill : "#E2E8F0",
                              opacity: isSelected ? 1 : 0.88,
                            }}
                          />
                        </div>
                        <span className="mt-1.5 text-[10px] font-bold text-slate-500">
                          #{idx + 1}
                        </span>
                      </button>
                    );
                  })}
                </div>

                <div
                  className="mt-2 grid gap-2.5 px-2"
                  style={{
                    gridTemplateColumns: `repeat(${Math.max(1, chartPosts.length)}, minmax(0, 1fr))`,
                  }}
                >
                  {chartPosts.map((post) => {
                    const pKey = `${post.platform}:${post.external_post_id}`;
                    const isSelected = selectedPostKey === pKey;
                    const shortDate = post.publish_date
                      ? data && data.days > 365
                        ? `${post.publish_date.slice(8, 10)}/${post.publish_date.slice(5, 7)}/${post.publish_date.slice(2, 4)}`
                        : `${post.publish_date.slice(8, 10)}/${post.publish_date.slice(5, 7)}`
                      : post.title.slice(0, 10);
                    return (
                      <button
                        key={`lbl-${pKey}`}
                        type="button"
                        onClick={() =>
                          setSelectedPostKey((prev) =>
                            prev === pKey ? null : pKey
                          )
                        }
                        className="flex flex-col items-center gap-1 text-center group"
                      >
                        <PlatformBrandLogo platform={post.platform} size={20} />
                        <span
                          className={`line-clamp-2 text-[10px] leading-tight ${
                            isSelected
                              ? "font-extrabold text-[#0284C7]"
                              : "font-medium text-slate-600 group-hover:text-slate-900"
                          }`}
                        >
                          {shortDate}
                        </span>
                        {post.platform === "tiktok" && (
                          <span
                            title={`Lượt thả tim TikTok: ${formatNumber(post.reactions)}`}
                            className="inline-flex items-center gap-0.5 rounded border border-rose-200/80 bg-rose-50 px-1 py-0.5 text-[9.5px] font-bold leading-none text-rose-700 whitespace-nowrap"
                          >
                            ❤️ {formatCompact(post.reactions)} Tim
                          </span>
                        )}
                      </button>
                    );
                  })}
                </div>
              </div>
            </div>
          )}
        </div>

        {/* 6-Emotion Reaction Breakdown Card OR Dedicated TikTok Heart & Performance Card */}
        {platformFilter === "tiktok" ? (
          <div
            data-testid="tiktok-heart-performance-card"
            className="xl:col-span-4 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs flex flex-col justify-between"
          >
            <div>
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-base font-extrabold text-slate-900">
                  ❤️ Thả tim &amp; Hiệu suất TikTok
                </h2>
                <span className="rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-extrabold text-rose-600 border border-rose-200">
                  ❤️ {formatNumber(tiktokOverview.focus.likes)} tim
                </span>
              </div>

              {selectedPost && selectedPost.platform === "tiktok" ? (
                <div className="mt-2 rounded-xl border border-sky-200 bg-sky-50/70 p-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <PlatformBrandLogo platform="tiktok" size={18} />
                      <span className="text-xs font-bold text-[#0284C7] truncate">
                        Đang xem riêng 1 bài TikTok
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedPostKey(null)}
                      className="text-[11px] font-bold text-slate-500 hover:text-slate-800"
                    >
                      Xem tất cả
                    </button>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs font-semibold text-slate-800">
                    {selectedPost.title}
                  </p>
                </div>
              ) : (
                <p className="mt-1 text-xs text-slate-500">
                  Thống kê lượt thả tim &amp; tỷ lệ chuyển đổi tương tác TikTok từ{" "}
                  <strong>{isoToDmy(appliedStartIso)}</strong> đến{" "}
                  <strong>{isoToDmy(appliedEndIso)}</strong>.
                </p>
              )}

              {/* 1. TikTok Hearts Bar in Date Range X -> Y */}
              <div className="mt-3.5 rounded-xl border border-rose-100 bg-gradient-to-br from-rose-50/80 via-white to-pink-50/60 p-3.5">
                <div className="flex items-center justify-between gap-2 text-xs">
                  <span className="inline-flex items-center gap-1.5 font-extrabold text-slate-900">
                    <span className="text-base leading-none">❤️</span>
                    <span>Lượt thả tim (Likes)</span>
                  </span>
                  <span className="font-black text-rose-600 text-sm">
                    {formatNumber(tiktokOverview.focus.likes)}{" "}
                    <span className="text-[11px] font-semibold text-slate-500">
                      ({tiktokOverview.focus.heartSharePct}% tương tác)
                    </span>
                  </span>
                </div>
                <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-rose-100/90">
                  <div
                    className="h-full rounded-full bg-gradient-to-r from-[#FE2C55] via-rose-500 to-pink-500 transition-all duration-300"
                    style={{
                      width: `${
                        tiktokOverview.focus.likes > 0
                          ? Math.max(6, Math.min(100, tiktokOverview.focus.heartSharePct))
                          : 0
                      }%`,
                    }}
                  />
                </div>
                <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-600">
                  <span>
                    👁️ Lượt xem:{" "}
                    <strong className="text-teal-700">
                      {formatNumber(tiktokOverview.focus.views)}
                    </strong>
                  </span>
                  <span>
                    💬 Bình luận:{" "}
                    <strong className="text-slate-800">
                      {formatNumber(tiktokOverview.focus.comments)}
                    </strong>
                  </span>
                  <span>
                    ↗️ Chia sẻ:{" "}
                    <strong className="text-slate-800">
                      {formatNumber(tiktokOverview.focus.shares)}
                    </strong>
                  </span>
                </div>
              </div>

              {/* 2. Engagement Rate & Heart Rate */}
              <div className="mt-3 grid grid-cols-2 gap-2.5">
                <div className="rounded-xl border border-sky-100 bg-sky-50/55 p-3">
                  <div className="text-[11px] font-bold text-slate-600">
                    📈 Engagement Rate
                  </div>
                  <div className="mt-1 text-lg font-black text-[#0284C7]">
                    {tiktokOverview.focus.engagementRateText}
                  </div>
                  <div className="mt-0.5 text-[10.5px] text-slate-500">
                    Tương tác / Lượt xem (
                    {formatCompact(tiktokOverview.focus.engagements)}/
                    {formatCompact(tiktokOverview.focus.views)})
                  </div>
                </div>

                <div className="rounded-xl border border-rose-100 bg-rose-50/55 p-3">
                  <div className="text-[11px] font-bold text-slate-600">
                    ❤️ Heart Rate
                  </div>
                  <div className="mt-1 text-lg font-black text-rose-600">
                    {tiktokOverview.focus.heartRateText}
                  </div>
                  <div className="mt-0.5 text-[10.5px] text-slate-500">
                    Thả tim / Lượt xem (
                    {formatCompact(tiktokOverview.focus.likes)}/
                    {formatCompact(tiktokOverview.focus.views)})
                  </div>
                </div>
              </div>

              {/* 3. TikTok Channel Overview from accounts */}
              <div className="mt-3 rounded-xl border border-slate-200/90 bg-slate-50/75 p-3">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-extrabold text-slate-900">
                    📊 Tổng quan kênh TikTok
                  </span>
                  {tiktokOverview.displayName && (
                    <span className="max-w-[155px] truncate rounded-md bg-white px-2 py-0.5 text-[10.5px] font-bold text-slate-700 border border-slate-200">
                      {tiktokOverview.displayName}
                    </span>
                  )}
                </div>

                {tiktokOverview.connected ? (
                  <>
                    <div className="mt-2.5 grid grid-cols-3 gap-2 text-center">
                      <div className="rounded-lg bg-white p-2 border border-slate-200/70">
                        <div className="text-[10.5px] font-semibold text-slate-500">
                          Follower
                        </div>
                        <div className="mt-0.5 text-xs font-extrabold text-slate-900">
                          {formatNumber(tiktokOverview.followers)}
                        </div>
                      </div>
                      <div className="rounded-lg bg-white p-2 border border-slate-200/70">
                        <div className="text-[10.5px] font-semibold text-slate-500">
                          Tổng Tim kênh
                        </div>
                        <div className="mt-0.5 text-xs font-extrabold text-rose-600">
                          {formatNumber(tiktokOverview.channelTotalLikes)}
                        </div>
                      </div>
                      <div className="rounded-lg bg-white p-2 border border-slate-200/70">
                        <div className="text-[10.5px] font-semibold text-slate-500">
                          Bài công khai
                        </div>
                        <div className="mt-0.5 text-xs font-extrabold text-[#0284C7]">
                          {formatNumber(tiktokOverview.publicPostsTotal)}
                        </div>
                      </div>
                    </div>

                    {tiktokOverview.missingScopes.length > 0 && (
                      <div className="mt-2.5 flex items-center justify-between gap-2 rounded-lg border border-amber-200 bg-amber-50 px-2.5 py-2 text-[11px] text-amber-900">
                        <span className="leading-snug">
                          Cần bật thêm quyền Display API{" "}
                          <code className="rounded bg-amber-100 px-1 py-0.5 font-bold">
                            {tiktokOverview.missingScopes.join(" + ")}
                          </code>{" "}
                          để đồng bộ đủ chỉ số kênh &amp; video.
                        </span>
                        <Link
                          to="/social/accounts"
                          className="shrink-0 rounded-lg bg-amber-600 px-2.5 py-1 text-[11px] font-bold text-white hover:bg-amber-700"
                        >
                          Cấp quyền
                        </Link>
                      </div>
                    )}
                  </>
                ) : (
                  <div className="mt-2 flex items-center justify-between gap-2.5 rounded-lg border border-dashed border-slate-300 bg-white p-2.5">
                    <span className="text-[11px] leading-snug text-slate-600">
                      {tiktokOverview.hasAnyAccountRow
                        ? "Token TikTok cần kết nối lại (kèm quyền user.info.stats + video.list) để cập nhật Follower, Tổng Tim và bài công khai."
                        : "Chưa kết nối tài khoản TikTok. Hãy kết nối kênh kèm quyền Display API user.info.stats + video.list."}
                    </span>
                    <Link
                      to="/social/accounts"
                      className="shrink-0 rounded-lg bg-[#0284C7] px-2.5 py-1.5 text-[11px] font-bold text-white hover:bg-[#0369A1]"
                    >
                      Tài khoản MXH
                    </Link>
                  </div>
                )}
              </div>
            </div>

            <div className="mt-4 rounded-xl bg-slate-50 p-3 text-[11px] leading-relaxed text-slate-600 border border-slate-100">
              <strong>Ghi chú TikTok:</strong> TikTok thống kê trên các bài đăng công khai (
              <code className="rounded bg-slate-200/70 px-1 py-0.5 text-[10.5px] font-bold text-slate-800">
                PUBLIC_TO_EVERYONE
              </code>
              ) với 4 chỉ số gốc: <strong>Lượt xem</strong>,{" "}
              <strong>❤️ Thả tim</strong>, <strong>Bình luận</strong> và{" "}
              <strong>Chia sẻ</strong>.
            </div>
          </div>
        ) : (
          <div className="xl:col-span-4 rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between gap-2">
                <h2 className="text-base font-extrabold text-slate-900">
                  Biểu đồ thả cảm xúc
                </h2>
                <span className="rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-extrabold text-rose-600 border border-rose-200">
                  Tổng: {formatNumber(emotionTotalSum)}
                </span>
              </div>

              {selectedPost ? (
                <div className="mt-2 rounded-xl border border-sky-200 bg-sky-50/70 p-2.5">
                  <div className="flex items-center justify-between gap-2">
                    <div className="flex items-center gap-1.5 min-w-0">
                      <PlatformBrandLogo platform={selectedPost.platform} size={18} />
                      <span className="text-xs font-bold text-[#0284C7] truncate">
                        Đang xem riêng 1 bài viết
                      </span>
                    </div>
                    <button
                      type="button"
                      onClick={() => setSelectedPostKey(null)}
                      className="text-[11px] font-bold text-slate-500 hover:text-slate-800"
                    >
                      Xem tất cả
                    </button>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs font-semibold text-slate-800">
                    {selectedPost.title}
                  </p>
                </div>
              ) : (
                <p className="mt-1 text-xs text-slate-500">
                  Phân bổ chi tiết 6 cảm xúc trong giai đoạn {isoToDmy(appliedStartIso)} – {isoToDmy(appliedEndIso)}.
                </p>
              )}

              <div className="mt-4 space-y-3">
                {EMOTION_META.map((em) => {
                  const count = Math.max(0, emotionTargetBreakdown[em.key] || 0);
                  const pct =
                    emotionTotalSum > 0
                      ? Math.round((count / emotionTotalSum) * 1000) / 10
                      : 0;
                  return (
                    <div key={em.key}>
                      <div className="flex items-center justify-between text-xs">
                        <span className="inline-flex items-center gap-2 font-bold text-slate-800">
                          <span className="text-base leading-none">{em.emoji}</span>
                          <span>{em.label}</span>
                        </span>
                        <span className="font-extrabold text-slate-900">
                          {formatNumber(count)}{" "}
                          <span className="font-semibold text-slate-400">
                            ({pct}%)
                          </span>
                        </span>
                      </div>
                      <div className="mt-1.5 h-2.5 w-full overflow-hidden rounded-full bg-slate-100">
                        <div
                          className={`h-full rounded-full transition-all duration-300 ${em.bgBar}`}
                          style={{ width: `${count > 0 ? Math.max(4, pct) : 0}%` }}
                        />
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className="mt-4 rounded-xl bg-slate-50 p-3 text-[11px] leading-relaxed text-slate-500">
              <strong>Ghi chú dữ liệu:</strong> Facebook Fanpage trả đầy đủ 6 loại cảm xúc (Thích, Yêu thích, Haha, Wow, Buồn, Phẫn nộ). TikTok ghi nhận lượt thả tim vào nhóm Thích/Tim; Zalo OA cung cấp Lượt xem &amp; Chia sẻ bài viết.
            </div>
          </div>
        )}
      </div>

      {/* SECTION 3: DETAILED PER-POST ENGAGEMENT TABLE */}
      <div className="rounded-2xl border border-slate-200/90 bg-white p-5 shadow-xs">
        <div className="flex flex-col gap-3 md:flex-row md:items-center md:justify-between">
          <div>
            <h2 className="text-base font-extrabold text-slate-900">
              Chi tiết tương tác theo từng bài viết ({sortedPosts.length} bài trong giai đoạn {isoToDmy(appliedStartIso)} → {isoToDmy(appliedEndIso)})
            </h2>
            <p className="text-xs text-slate-500">
              Bấm vào dòng bài viết bất kỳ để xem biểu đồ phân tách cảm xúc riêng của bài đó ở khung phía trên.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="relative">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Tìm nội dung hoặc mã bài..."
                className="w-56 rounded-xl border border-slate-200 bg-slate-50 py-1.5 pl-8 pr-3 text-xs text-slate-800 placeholder:text-slate-400 focus:border-[#0284C7] focus:bg-white focus:outline-none"
              />
            </div>

            <select
              value={postSort}
              onChange={(e) => setPostSort(e.target.value as PostSortKey)}
              aria-label="Sắp xếp bài viết"
              className="rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs font-bold text-slate-700 focus:border-[#0284C7] focus:bg-white focus:outline-none"
            >
              <option value="engagements">Sắp xếp: Tổng tương tác cao nhất</option>
              <option value="reactions">Sắp xếp: Thả cảm xúc nhiều nhất</option>
              <option value="views">Sắp xếp: Lượt xem cao nhất</option>
              <option value="shares">Sắp xếp: Chia sẻ nhiều nhất</option>
              <option value="newest">Sắp xếp: Ngày đăng mới nhất</option>
            </select>
          </div>
        </div>

        <div className="mt-4 overflow-x-auto">
          <table className="w-full min-w-[780px] border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 bg-slate-50/80 text-[11px] font-extrabold uppercase tracking-wider text-slate-500">
                <th className="py-3 pl-3 pr-3">Bài viết</th>
                <th className="px-3 py-3">Nền tảng</th>
                <th className="px-3 py-3 text-right">Lượt xem</th>
                <th className="px-3 py-3 text-right">Tổng tương tác</th>
                <th className="px-3 py-3">Thả cảm xúc chi tiết</th>
                <th className="px-3 py-3 text-right">Bình luận</th>
                <th className="px-3 py-3 text-right">Chia sẻ</th>
                <th className="py-3 pl-3 pr-3 text-center">Liên kết</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {sortedPosts.length === 0 ? (
                <tr>
                  <td colSpan={8} className="py-10 text-center text-sm text-slate-500">
                    {loading
                      ? "Đang tải danh sách bài viết từ các nền tảng..."
                      : `Không có bài viết nào trong khoảng ${isoToDmy(appliedStartIso)} → ${isoToDmy(appliedEndIso)}.`}
                  </td>
                </tr>
              ) : (
                sortedPosts.map((post) => {
                  const pKey = `${post.platform}:${post.external_post_id}`;
                  const isSelected = selectedPostKey === pKey;
                  const nonZeroEmotions = EMOTION_META.filter(
                    (em) => (post.reactions_breakdown?.[em.key] || 0) > 0
                  );

                  return (
                    <tr
                      key={pKey}
                      onClick={() =>
                        setSelectedPostKey((prev) => (prev === pKey ? null : pKey))
                      }
                      className={`cursor-pointer transition ${
                        isSelected ? "bg-sky-50/90" : "hover:bg-slate-50/80"
                      }`}
                    >
                      <td className="py-3 pl-3 pr-3 max-w-[320px]">
                        <div className="flex items-center gap-3">
                          {post.thumb_url ? (
                            <img
                              src={post.thumb_url}
                              alt=""
                              loading="lazy"
                              referrerPolicy="no-referrer"
                              onError={(e) => {
                                (e.currentTarget as HTMLImageElement).style.display =
                                  "none";
                              }}
                              className="h-10 w-14 shrink-0 rounded-lg border border-slate-200 object-cover bg-slate-100"
                            />
                          ) : (
                            <div className="flex h-10 w-14 shrink-0 items-center justify-center rounded-lg border border-slate-200 bg-slate-50 text-slate-400">
                              <BarChart3 className="h-4 w-4" />
                            </div>
                          )}
                          <div className="min-w-0">
                            <div className="line-clamp-2 font-bold text-slate-900">
                              {post.title}
                            </div>
                            <div className="mt-0.5 flex items-center gap-2 text-[11px] text-slate-500">
                              <span>{formatVnDateTime(post.created_at)}</span>
                              {post.status === "hide" && (
                                <span className="rounded bg-amber-100 px-1.5 py-0.2 text-[10px] font-bold text-amber-800">
                                  Đang ẩn
                                </span>
                              )}
                            </div>
                          </div>
                        </div>
                      </td>

                      <td className="px-3 py-3 whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          <PlatformBrandLogo platform={post.platform} size={22} />
                          <div>
                            <div className="font-bold text-slate-800">
                              {PLATFORM_META[post.platform].shortLabel}
                            </div>
                            <div className="text-[10px] text-slate-500 truncate max-w-[120px]">
                              {post.account_name}
                            </div>
                          </div>
                        </div>
                      </td>

                      <td className="px-3 py-3 text-right font-bold text-teal-700 whitespace-nowrap">
                        {formatNumber(post.views)}
                      </td>

                      <td className="px-3 py-3 text-right whitespace-nowrap">
                        <span className="inline-flex items-center rounded-lg bg-sky-50 px-2.5 py-1 font-extrabold text-[#0284C7] border border-sky-200/80">
                          {formatNumber(post.engagements)}
                        </span>
                      </td>

                      <td className="px-3 py-3">
                        {post.platform === "tiktok" ? (
                          <span
                            title={`Lượt thả tim TikTok: ${formatNumber(post.reactions)}`}
                            className={`inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-[11px] font-bold ${
                              post.reactions > 0
                                ? "border-rose-200 bg-rose-50 text-rose-700"
                                : "border-slate-200 bg-slate-50 text-slate-500"
                            }`}
                          >
                            <span>❤️</span>
                            <span>{formatNumber(post.reactions)} Tim</span>
                          </span>
                        ) : post.reactions > 0 ? (
                          <div className="flex flex-wrap items-center gap-1">
                            {nonZeroEmotions.length > 0 ? (
                              nonZeroEmotions.map((em) => (
                                <span
                                  key={em.key}
                                  className={`inline-flex items-center gap-0.5 rounded-md border px-1.5 py-0.5 text-[11px] font-bold ${em.badgeCls}`}
                                >
                                  <span>{em.emoji}</span>
                                  <span>
                                    {formatNumber(post.reactions_breakdown[em.key])}
                                  </span>
                                </span>
                              ))
                            ) : (
                              <span className="font-bold text-rose-600">
                                ❤️ {formatNumber(post.reactions)}
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-slate-400">0</span>
                        )}
                      </td>

                      <td className="px-3 py-3 text-right font-semibold text-slate-700 whitespace-nowrap">
                        <span className="inline-flex items-center gap-1">
                          <MessageCircle className="h-3 w-3 text-slate-400" />
                          {formatNumber(post.comments)}
                        </span>
                      </td>

                      <td className="px-3 py-3 text-right font-semibold text-slate-700 whitespace-nowrap">
                        <span className="inline-flex items-center gap-1">
                          <Share2 className="h-3 w-3 text-slate-400" />
                          {formatNumber(post.shares)}
                        </span>
                      </td>

                      <td
                        className="py-3 pl-3 pr-3 text-center whitespace-nowrap"
                        onClick={(e) => e.stopPropagation()}
                      >
                        {post.external_url ? (
                          <a
                            href={post.external_url}
                            target="_blank"
                            rel="noreferrer"
                            title="Mở bài viết trên nền tảng gốc"
                            className="inline-flex items-center justify-center rounded-lg border border-slate-200 bg-white p-1.5 text-slate-600 hover:border-[#0284C7] hover:text-[#0284C7]"
                          >
                            <ExternalLink className="h-3.5 w-3.5" />
                          </a>
                        ) : (
                          <span className="text-slate-300">—</span>
                        )}
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

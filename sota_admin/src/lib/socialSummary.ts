import { ApiError, apiFetch } from "./api";
import type { SocialPost } from "./types";

const PURE_HASHTAG_LINE_RE = /^(?:#[^\s#]+\s*)+$/;
const ZALO_OA_HTML_TAG_RE =
  /<\/?(?:p|div|br|span|strong|b|em|i|u|s|a|ul|ol|li|h[1-6]|blockquote|article|section|hr)\b[^>]*>/i;

/**
 * Convert HTML-wrapped text blocks returned by Zalo OA `/v2.0/article/getdetail`
 * (e.g. `<p>Đoạn 1</p>`) back into clean plain text for the Zalo OA textarea/preview.
 */
export function zaloOaHtmlToPlainText(raw?: string | null): string {
  const val = String(raw || "");
  if (!val || !ZALO_OA_HTML_TAG_RE.test(val)) {
    return val.trim();
  }
  const normalized = val
    .replace(/<br\s*\/?>/gi, "\n")
    .replace(/<\/(?:p|div|li|h[1-6]|blockquote|article|section)>/gi, "\n\n")
    .replace(/<[^>]+>/g, "");
  let decoded = normalized;
  if (typeof DOMParser !== "undefined") {
    const doc = new DOMParser().parseFromString(`<body>${normalized}</body>`, "text/html");
    decoded = doc.body.textContent || normalized;
  } else {
    decoded = normalized
      .replace(/&nbsp;|&#160;/gi, " ")
      .replace(/&lt;/gi, "<")
      .replace(/&gt;/gi, ">")
      .replace(/&quot;/gi, '"')
      .replace(/&#0*39;|&apos;/gi, "'")
      .replace(/&amp;/gi, "&");
  }
  return decoded
    .replace(/\u00a0/g, " ")
    .replace(/\r\n/g, "\n")
    .split("\n")
    .map((ln) => ln.trim())
    .join("\n")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

function collapseInlineWhitespace(value: string): string {
  return value.replace(/[\u0000-\u001F\u007F]+/g, " ").replace(/\s+/g, " ").trim();
}

function truncateAtWordBoundary(value: string, maxChars: number): string {
  const clean = collapseInlineWhitespace(value);
  if (clean.length <= maxChars) {
    return clean;
  }
  if (maxChars <= 4) {
    return clean.slice(0, maxChars);
  }
  const cutoff = maxChars - 3;
  let prefix = clean.slice(0, cutoff);
  const lastSpace = prefix.lastIndexOf(" ");
  if (lastSpace >= Math.floor(cutoff * 0.6)) {
    prefix = prefix.slice(0, lastSpace);
  }
  return prefix.replace(/[\s,;:\-—–]+$/g, "") + "...";
}

/**
 * Deterministic plain-text summary extractor invoked ONLY when the user
 * explicitly clicks the "Tự trích từ nội dung" button (never via AI and never implicitly).
 */
export function extractSummaryFromBody(bodyText: string, maxChars = 300): string {
  const rawLines = String(bodyText || "")
    .replace(/\r\n/g, "\n")
    .split("\n")
    .map((ln) => ln.trim())
    .filter(Boolean);
  if (rawLines.length === 0) {
    return "";
  }
  const proseLines = rawLines.filter((ln) => !PURE_HASHTAG_LINE_RE.test(ln));
  const chosenLines = proseLines.length > 0 ? proseLines : rawLines;
  return truncateAtWordBoundary(chosenLines.join(" "), maxChars);
}

export const ZALO_OA_SUMMARY_REQUIRED_MSG =
  'Kênh Zalo OA yêu cầu nhập Tóm tắt (1–300 ký tự) trước khi đăng, hẹn giờ hoặc cập nhật lên trang. Vui lòng nhập Tóm tắt hoặc nhấn "Tự trích từ nội dung" (bạn vẫn có thể Lưu nháp khi để trống).';

export const ALL_SOCIAL_DRAFT_STORAGE_KEYS = [
  "sota_social_composer_draft_multi",
  "sota_social_composer_draft_zalo_oa",
  "sota_social_composer_draft_zalo_personal",
  "sota_social_composer_draft_facebook_page",
  "sota_social_composer_draft_tiktok",
] as const;

function stableValue(val: unknown): unknown {
  if (Array.isArray(val)) {
    return val.map(stableValue);
  }
  if (val && typeof val === "object") {
    const rec = val as Record<string, unknown>;
    const out: Record<string, unknown> = {};
    for (const k of Object.keys(rec).sort()) {
      out[k] = stableValue(rec[k]);
    }
    return out;
  }
  return val;
}

/**
 * Computes a deterministic fingerprint combining timestamps, state, content, media,
 * and every target's payload so even sub-second mutations across views/tabs are detected.
 */
export function computeSocialPostFingerprint(post: SocialPost): string {
  return JSON.stringify({
    id: post.id,
    state: post.state,
    updated_at: post.updated_at || "",
    scheduled_at: post.scheduled_at || "",
    title: post.title || "",
    body_text: post.body_text || "",
    media: (post.media || []).map((m) => ({
      bucket: m.bucket,
      filename: m.filename,
      media_kind: m.media_kind,
      role: m.role || "",
      caption: m.caption || "",
      alt_text: m.alt_text || "",
    })),
    targets: [...(post.targets || [])]
      .sort((a, b) => a.id - b.id)
      .map((t) => ({
        id: t.id,
        platform: t.platform,
        social_account_id: t.social_account_id,
        state: t.state,
        updated_at: t.updated_at || "",
        payload: stableValue(t.platform_payload || {}),
      })),
  });
}

/**
 * Invalidates or marks stale any `sota_social_composer_draft_*` sessionStorage entry
 * referencing `postId`.
 * - `"deleted"` or `"dispatched"`: removes matching cache entries completely.
 * - `"updated"`: marks matching entries in other views with `forceReloadFromDb: true, isDirty: false`
 *   so returning to that view re-populates fresh data from the DB instead of restoring stale fields.
 */
export function invalidateSocialDraftCachesForPost(
  postId: number,
  action: "updated" | "deleted" | "dispatched" = "updated",
  opts?: { exceptKey?: string }
): void {
  if (!postId || postId <= 0 || typeof window === "undefined") {
    return;
  }
  for (const key of ALL_SOCIAL_DRAFT_STORAGE_KEYS) {
    if (opts?.exceptKey && key === opts.exceptKey) {
      continue;
    }
    try {
      const raw = window.sessionStorage.getItem(key);
      if (!raw) continue;
      const parsed = JSON.parse(raw) as Record<string, unknown>;
      if (Number(parsed?.postId || 0) !== postId) continue;
      if (action === "deleted" || action === "dispatched") {
        window.sessionStorage.removeItem(key);
      } else {
        window.sessionStorage.setItem(
          key,
          JSON.stringify({
            postId,
            isDirty: false,
            forceReloadFromDb: true,
          })
        );
      }
    } catch {
      try {
        window.sessionStorage.removeItem(key);
      } catch {
        // ignore storage errors
      }
    }
  }
}

/**
 * Cancels any pending `queued` schedule/publish jobs on `postId` before saving the post back as a draft,
 * cleanly transitioning `queued` targets and `scheduled` post state back to `draft`.
 */
export async function cancelQueuedJobsForPost(postId: number): Promise<boolean> {
  if (!postId || postId <= 0) return false;
  const freshPost = await apiFetch<SocialPost>(`/api/admin/social/posts/${postId}`);
  const queuedJobIds = new Set<number>();
  for (const t of freshPost.targets || []) {
    if (t.active_job && t.active_job.state === "queued" && t.active_job.job_id > 0) {
      queuedJobIds.add(t.active_job.job_id);
    }
  }
  if (queuedJobIds.size === 0) {
    return false;
  }
  let cancelledAny = false;
  for (const jobId of queuedJobIds) {
    try {
      await apiFetch(`/api/admin/social/jobs/${jobId}/cancel`, {
        method: "POST",
      });
      cancelledAny = true;
    } catch (err) {
      if (!(err instanceof ApiError && err.status === 409)) {
        throw err;
      }
    }
  }
  return cancelledAny;
}

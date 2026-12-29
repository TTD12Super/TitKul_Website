const TOKEN_KEY = "sota_admin_access_token";

export class ApiError extends Error {
  status: number;
  code: string;
  retryable: boolean;
  platform?: string | null;

  constructor(
    status: number,
    message: string,
    code = "api_error",
    retryable = false,
    platform?: string | null
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.retryable = retryable;
    this.platform = platform;
  }
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY) || sessionStorage.getItem(TOKEN_KEY);
}

export function setStoredToken(token: string, remember = true): void {
  if (remember) {
    localStorage.setItem(TOKEN_KEY, token);
    sessionStorage.removeItem(TOKEN_KEY);
  } else {
    sessionStorage.setItem(TOKEN_KEY, token);
    localStorage.removeItem(TOKEN_KEY);
  }
}

export function clearStoredToken(): void {
  localStorage.removeItem(TOKEN_KEY);
  sessionStorage.removeItem(TOKEN_KEY);
}

export function buildHeaders(initHeaders?: HeadersInit, isJson = true): Headers {
  const headers = new Headers(initHeaders || {});
  const token = getStoredToken();
  if (token && !headers.has("Authorization")) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (isJson && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (!headers.has("Accept")) {
    headers.set("Accept", "application/json");
  }
  return headers;
}

export async function apiFetch<T = unknown>(
  path: string,
  options: RequestInit & { json?: unknown; skipAuthRedirect?: boolean } = {}
): Promise<T> {
  const { json, skipAuthRedirect = false, ...rest } = options;
  const isFormData = rest.body instanceof FormData;
  const headers = buildHeaders(rest.headers, json !== undefined && !isFormData);
  const body =
    json !== undefined ? JSON.stringify(json) : rest.body;

  const response = await fetch(path, {
    ...rest,
    headers,
    body,
  });

  if (response.status === 204) {
    return undefined as T;
  }

  const contentType = response.headers.get("content-type") || "";
  let parsed: Record<string, unknown> | null = null;
  if (contentType.includes("application/json")) {
    try {
      parsed = (await response.json()) as Record<string, unknown>;
    } catch {
      parsed = null;
    }
  }

  if (!response.ok) {
    if (response.status === 401 && !skipAuthRedirect && !path.startsWith("/api/auth/login")) {
      clearStoredToken();
      window.dispatchEvent(new CustomEvent("sota:unauthorized"));
    }

    let message = `Yêu cầu thất bại (HTTP ${response.status})`;
    let code = `http_${response.status}`;
    let retryable = false;
    let platform: string | null = null;

    if (parsed) {
      if (typeof parsed.message === "string" && parsed.message) {
        message = parsed.message;
      } else if (typeof parsed.detail === "string" && parsed.detail) {
        message = parsed.detail;
      } else if (Array.isArray(parsed.detail)) {
        message = parsed.detail
          .map((e: Record<string, unknown>) => String(e.msg || "Dữ liệu không hợp lệ"))
          .join("; ");
      }
      if (typeof parsed.code === "string") code = parsed.code;
      if (typeof parsed.retryable === "boolean") retryable = parsed.retryable;
      if (typeof parsed.platform === "string") platform = parsed.platform;
    } else {
      const txt = await response.text().catch(() => "");
      if (txt) message = txt.slice(0, 240);
    }

    throw new ApiError(response.status, message, code, retryable, platform);
  }

  if (parsed !== null) {
    return parsed as T;
  }
  return (await response.text()) as unknown as T;
}

export async function fetchAuthenticatedBlob(path: string, init?: RequestInit): Promise<Blob> {
  const headers = buildHeaders(init?.headers, false);
  headers.delete("Accept");
  const isJsonBody = init?.body && typeof init.body === "string";
  if (isJsonBody) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(path, { ...init, headers });
  if (!response.ok) {
    let errMsg = `Không tải được tệp (HTTP ${response.status})`;
    try {
      const data = await response.json();
      errMsg = data.message || data.detail || errMsg;
    } catch {
      // ignore non-json error body
    }
    throw new ApiError(response.status, errMsg);
  }
  return await response.blob();
}

export async function downloadAuthenticatedFile(path: string, fallbackFilename: string): Promise<void> {
  const blob = await fetchAuthenticatedBlob(path);
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fallbackFilename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 5000);
}

export function thumbUrl(bucket: string, filename: string, spec = "240x200x1"): string {
  const cleanSpec = spec && /^\d+x\d+x[12]$/.test(spec) ? spec : "240x200x1";
  return `/api/media/thumb/${cleanSpec}/${encodeURIComponent(bucket)}/${encodeURIComponent(filename)}`;
}

export function vietnameseSlug(input: string): string {
  return input
    .toLowerCase()
    .replace(/đ/g, "d")
    .normalize("NFD")
    .replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-")
    .replace(/^-+|-+$/g, "")
    .slice(0, 240);
}

export function formatUnixTime(ts?: number | string | null): string {
  if (!ts) return "—";
  const num = typeof ts === "string" ? Number(ts) : ts;
  if (!Number.isFinite(num) || num <= 0) {
    if (typeof ts === "string" && ts.includes("T")) {
      const d = new Date(ts);
      return Number.isNaN(d.getTime()) ? ts : d.toLocaleString("vi-VN");
    }
    return "—";
  }
  const ms = num > 1e12 ? num : num * 1000;
  return new Date(ms).toLocaleString("vi-VN");
}

export function formatCurrencyVND(amount?: number | string | null): string {
  const num = Number(amount || 0);
  if (!Number.isFinite(num)) return "0 ₫";
  return new Intl.NumberFormat("vi-VN", { style: "currency", currency: "VND" }).format(num);
}

export function formatBytes(bytes?: number | null): string {
  const b = Number(bytes || 0);
  if (!b || b < 1024) return `${b} B`;
  if (b < 1024 * 1024) return `${(b / 1024).toFixed(1)} KB`;
  return `${(b / (1024 * 1024)).toFixed(2)} MB`;
}

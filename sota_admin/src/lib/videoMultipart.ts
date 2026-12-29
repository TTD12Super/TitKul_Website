import { createSHA256 } from "hash-wasm";
import { apiFetch } from "./api";

const CHUNK_SIZE = 6 * 1024 * 1024;
export const MAX_LOCAL_VIDEO_BYTES = 500 * 1024 * 1024; // 500 MiB safe server limit

interface UploadSession {
  session_id: string;
  chunk_size: number;
  part_count: number;
  filename: string;
  storage?: "local";
}

export interface UploadedLocalVideoResult {
  bucket: string;
  filename: string;
  size: number;
  size_bytes: number;
  storage: "local";
  container: string;
  mime_type: string;
  video_codec: string;
  duration_sec: number;
  width: number;
  height: number;
}

export async function uploadVideoToLocalServer(
  file: File,
  onProgress: (percent: number) => void,
  signal?: AbortSignal
): Promise<UploadedLocalVideoResult> {
  const extension = "." + (file.name.split(".").pop() || "").toLowerCase();
  if (![".mp4", ".mov", ".webm"].includes(extension)) {
    throw new Error("Định dạng video không hỗ trợ. Chỉ chấp nhận tệp .mp4, .mov hoặc .webm.");
  }
  if (!file.size || file.size <= 0) {
    throw new Error("Tệp video rỗng (0 byte).");
  }
  if (file.size > MAX_LOCAL_VIDEO_BYTES) {
    throw new Error(
      `Dung lượng video vượt giới hạn tối đa ${Math.round(MAX_LOCAL_VIDEO_BYTES / (1024 * 1024))} MB.`
    );
  }

  const hasher = await createSHA256();
  hasher.init();
  for (let offset = 0; offset < file.size; offset += CHUNK_SIZE) {
    if (signal?.aborted) {
      throw new DOMException("Đã hủy tải video", "AbortError");
    }
    const sliceBuf = await file.slice(offset, offset + CHUNK_SIZE).arrayBuffer();
    hasher.update(new Uint8Array(sliceBuf));
  }
  const sha256 = hasher.digest("hex");
  const storageKey = `sota_local_video_upload:${sha256}`;

  let session: UploadSession | null = null;
  try {
    session = JSON.parse(localStorage.getItem(storageKey) || "null") as UploadSession | null;
  } catch {
    localStorage.removeItem(storageKey);
  }

  let uploadedParts = new Set<number>();
  if (session?.session_id) {
    try {
      const state = await apiFetch<{ state: string; uploaded_parts: number[] }>(
        `/api/media/video-multipart/${session.session_id}`,
        { signal }
      );
      if (state.state === "uploading") {
        uploadedParts = new Set(state.uploaded_parts || []);
      } else {
        session = null;
        localStorage.removeItem(storageKey);
      }
    } catch {
      session = null;
      localStorage.removeItem(storageKey);
    }
  }

  if (!session) {
    session = await apiFetch<UploadSession>("/api/media/video-multipart", {
      method: "POST",
      json: { extension, size: file.size, sha256 },
      signal,
    });
    try {
      localStorage.setItem(storageKey, JSON.stringify(session));
    } catch {
      // ignore storage quota error
    }
  }

  const activeSessionId = session.session_id;
  try {
    for (let partNo = 1; partNo <= session.part_count; partNo += 1) {
      if (signal?.aborted) {
        throw new DOMException("Đã hủy tải video", "AbortError");
      }
      if (!uploadedParts.has(partNo)) {
        const startByte = (partNo - 1) * session.chunk_size;
        const endByte = Math.min(partNo * session.chunk_size, file.size);
        const partBlob = file.slice(startByte, endByte);
        await apiFetch(`/api/media/video-multipart/${activeSessionId}/parts/${partNo}`, {
          method: "PUT",
          headers: { "Content-Type": "application/octet-stream" },
          body: partBlob,
          signal,
        });
      }
      onProgress(Math.min(99, Math.round((partNo / session.part_count) * 96)));
    }

    const completed = await apiFetch<UploadedLocalVideoResult>(
      `/api/media/video-multipart/${activeSessionId}/complete`,
      {
        method: "POST",
        signal,
      }
    );
    onProgress(100);
    localStorage.removeItem(storageKey);
    return completed;
  } catch (err) {
    // If user explicitly aborted, clean up server temporary staging directory immediately!
    if (
      signal?.aborted ||
      (err instanceof DOMException && err.name === "AbortError")
    ) {
      localStorage.removeItem(storageKey);
      void apiFetch(`/api/media/video-multipart/${activeSessionId}`, {
        method: "DELETE",
      }).catch(() => {});
    }
    throw err;
  }
}

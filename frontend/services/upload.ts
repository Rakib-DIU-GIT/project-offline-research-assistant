import { apiUrl, ApiError } from "./api";
import type { UploadResponse } from "@/types/api";

/** Multipart upload with real byte-level progress (fetch cannot report upload progress). */
export function uploadFiles(
  files: File[],
  onProgress: (fraction: number) => void,
  signal?: AbortSignal,
): Promise<UploadResponse> {
  return new Promise((resolve, reject) => {
    const xhr = new XMLHttpRequest();
    const form = new FormData();
    files.forEach((f) => form.append("files", f, f.name));

    xhr.open("POST", apiUrl("/api/documents/upload"));
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable) onProgress(e.loaded / e.total);
    };
    xhr.onload = () => {
      let body: unknown = null;
      try {
        body = JSON.parse(xhr.responseText);
      } catch {
        /* handled below */
      }
      if (xhr.status >= 200 && xhr.status < 300 && body) {
        onProgress(1);
        resolve(body as UploadResponse);
        return;
      }
      const err = (body as { error?: { code: string; message: string } } | null)?.error;
      reject(new ApiError(xhr.status, err ?? { code: "upload_failed", message: `Upload failed (${xhr.status})` }));
    };
    xhr.onerror = () =>
      reject(new ApiError(0, { code: "backend_unreachable", message: "Cannot reach the local backend." }));
    xhr.onabort = () => reject(new ApiError(0, { code: "aborted", message: "Upload cancelled" }));
    signal?.addEventListener("abort", () => xhr.abort());
    xhr.send(form);
  });
}

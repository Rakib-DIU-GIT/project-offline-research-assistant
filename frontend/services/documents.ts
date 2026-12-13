import { request } from "./api";
import type { PaperDocument, PaperDocumentDetail } from "@/types/api";

export const documentsApi = {
  list: () => request<PaperDocument[]>("/api/documents"),
  get: (id: string) => request<PaperDocumentDetail>(`/api/documents/${id}`),
  remove: (id: string) => request<void>(`/api/documents/${id}`, { method: "DELETE" }),
  reprocess: (id: string) => request<PaperDocument>(`/api/documents/${id}/reprocess`, { method: "POST" }),
};

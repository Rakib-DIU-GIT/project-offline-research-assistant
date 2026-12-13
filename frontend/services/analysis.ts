import { request, apiUrl } from "./api";
import type { Analysis, AnalysisKind, ChatRequest, CitationDetail, FocusRequest } from "@/types/api";

interface Started {
  analysis_id: string;
}

export const analysisApi = {
  get: <R = unknown>(id: string) => request<Analysis<R>>(`/api/analysis/${id}`),
  list: (params?: { kind?: AnalysisKind; limit?: number }) => {
    const q = new URLSearchParams();
    if (params?.kind) q.set("kind", params.kind);
    q.set("limit", String(params?.limit ?? 50));
    return request<Analysis[]>(`/api/analysis?${q}`);
  },
  cancel: (id: string) => request<Analysis>(`/api/analysis/${id}/cancel`, { method: "POST" }),
  remove: (id: string) => request<void>(`/api/analysis/${id}`, { method: "DELETE" }),
  eventsUrl: (id: string) => apiUrl(`/api/analysis/${id}/events`),

  chat: (body: ChatRequest) => request<Started>("/api/research/chat", { method: "POST", json: body }),
  literatureReview: (body: FocusRequest) =>
    request<Started>("/api/literature-review/generate", { method: "POST", json: body }),
  researchGaps: (body: FocusRequest) => request<Started>("/api/research-gaps/analyze", { method: "POST", json: body }),
  compare: (document_ids: string[]) =>
    request<Started>("/api/papers/compare", { method: "POST", json: { document_ids } }),
  summarize: (documentId: string) => request<Started>(`/api/papers/${documentId}/summary`, { method: "POST", json: {} }),

  citation: (id: number) => request<CitationDetail>(`/api/citations/${id}`),
};

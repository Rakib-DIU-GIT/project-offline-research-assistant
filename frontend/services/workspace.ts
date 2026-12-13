import { request } from "./api";
import type { AnalysisKind, BulkDeleteResponse, ResetRequest, ResetResponse, WorkspaceSummary } from "@/types/api";

export const workspaceApi = {
  summary: () => request<WorkspaceSummary>("/api/workspace/summary"),
  bulkDeleteDocuments: (document_ids: string[]) =>
    request<BulkDeleteResponse>("/api/documents/bulk-delete", { method: "POST", json: { document_ids } }),
  clearAnalyses: (kind?: Exclude<AnalysisKind, "ingest">) =>
    request<{ deleted: number }>(`/api/analysis${kind ? `?kind=${kind}` : ""}`, { method: "DELETE" }),
  reset: (body: ResetRequest) => request<ResetResponse>("/api/workspace/reset", { method: "POST", json: body }),
};

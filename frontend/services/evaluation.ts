import { apiUrl, request } from "./api";
import type {
  EvaluationAggregate,
  EvaluationDataset,
  EvaluationRun,
  EvaluationRunSummary,
  ManualRating,
} from "@/types/api";

export const evaluationApi = {
  run: (body: { dataset: EvaluationDataset; k_values?: number[]; run_generation?: boolean }) =>
    request<{ analysis_id: string }>("/api/evaluation/run", { method: "POST", json: body }),
  results: () => request<EvaluationRunSummary[]>("/api/evaluation/results"),
  result: (id: string) => request<EvaluationRun>(`/api/evaluation/results/${id}`),
  aggregate: () => request<EvaluationAggregate>("/api/evaluation/results/aggregate"),
  exportUrl: (id: string, format: "csv" | "json") => apiUrl(`/api/evaluation/results/${id}/export?format=${format}`),
  ratings: () => request<ManualRating[]>("/api/evaluation/ratings"),
  rate: (body: { analysis_id: string; score: number; notes?: string }) =>
    request<ManualRating>("/api/evaluation/ratings", { method: "POST", json: body }),
};

"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useQuery } from "@/lib/use-query";
import { toast } from "sonner";
import { analysisApi } from "@/services/analysis";
import { errorMessage } from "@/services/api";
import { qk } from "@/lib/query-keys";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { Analysis, AnalysisKind } from "@/types/api";

const isLive = (a?: Analysis) => !!a && (a.status === "queued" || a.status === "running");

export function useAnalysis<R = unknown>(id: string | null | undefined) {
  return useQuery({
    queryKey: qk.analysis(id ?? null),
    queryFn: () => analysisApi.get<R>(id as string),
    enabled: !!id,
    // The SSE stream invalidates on completion; polling is only a safety net while the run is live.
    refetchInterval: (q) => (isLive(q.state.data as Analysis | undefined) ? 4000 : false),
  });
}

/** Latest analysis of a kind (as remembered by the analysis store). */
export function useLatestAnalysis<R = unknown>(kind: AnalysisKind) {
  const id = useAnalysisStore((s) => s.lastByKind[kind]);
  return { id: id ?? null, ...useAnalysis<R>(id) };
}

export function useAnalysisHistory(kind?: AnalysisKind, limit = 50) {
  return useQuery({
    queryKey: [...qk.analyses(kind), limit],
    queryFn: () => analysisApi.list({ kind, limit }),
    refetchInterval: (q) => (q.state.data?.some(isLive) ? 3000 : false),
  });
}

export function useCancelAnalysis() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: analysisApi.cancel,
    onSuccess: () => qc.invalidateQueries({ queryKey: qk.analysisRoot }),
    onError: (e) => toast.error("Could not cancel", { description: errorMessage(e) }),
  });
}

export function useDeleteAnalysis() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: analysisApi.remove,
    onSuccess: (_, id) => {
      useAnalysisStore.getState().forget(id);
      return qc.invalidateQueries({ queryKey: qk.analysisRoot });
    },
    onError: (e) => toast.error("Could not delete", { description: errorMessage(e) }),
  });
}

/** Factory for "start an analysis" mutations: tracks the new run so the pipeline panel attaches to it. */
function useStart<V>(kind: AnalysisKind, fn: (v: V) => Promise<{ analysis_id: string }>) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: fn,
    onSuccess: ({ analysis_id }) => {
      useAnalysisStore.getState().track(kind, analysis_id);
      void qc.invalidateQueries({ queryKey: qk.analysisRoot });
    },
    onError: (e) => toast.error("Could not start analysis", { description: errorMessage(e) }),
  });
}

export const useStartLiteratureReview = () =>
  useStart<{ document_ids: string[]; focus?: string }>("literature_review", analysisApi.literatureReview);
export const useStartResearchGaps = () =>
  useStart<{ document_ids: string[]; focus?: string }>("research_gaps", analysisApi.researchGaps);
export const useStartComparison = () =>
  useStart<string[]>("comparison", (ids) => analysisApi.compare(ids));
export const useStartSummary = () => useStart<string>("summary", analysisApi.summarize);

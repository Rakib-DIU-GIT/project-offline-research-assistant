"use client";

import { Loader2, Square } from "lucide-react";
import type { LucideIcon } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { useAnalysis, useAnalysisHistory, useCancelAnalysis } from "@/hooks/use-analysis";
import { useAnalysisStore } from "@/stores/analysis-store";
import { usePipelineStore } from "@/stores/pipeline-store";
import { STAGE_LABELS, STAGE_ORDER } from "@/lib/config";
import type { Analysis, AnalysisKind } from "@/types/api";
import { EmptyState } from "./empty-state";
import { ErrorState } from "./error-state";

interface Props<R> {
  kind: AnalysisKind;
  emptyIcon: LucideIcon;
  emptyTitle: string;
  emptyDescription: string;
  /** Rendered only when the latest run of this kind completed with a result. */
  children: (result: R, analysis: Analysis<R>) => React.ReactNode;
}

function Running({ id }: { id: string }) {
  const cancel = useCancelAnalysis();
  // Select stable references only (a fresh object from a selector would re-render forever).
  const runningId = usePipelineStore((s) => (s.state.analysisId === id ? STAGE_ORDER.find((k) => s.state.stages[k].status === "running") : undefined));
  const progress = usePipelineStore((s) => (runningId && s.state.analysisId === id ? s.state.stages[runningId].progress : null));
  const stage = runningId ? { label: STAGE_LABELS[runningId], p: progress } : null;
  return (
    <div className="space-y-3 rounded-lg border bg-card p-5" role="status" aria-live="polite">
      <div className="flex items-center gap-2 text-sm">
        <Loader2 className="size-4 animate-spin text-brand" />
        <span className="font-medium">{stage ? stage.label : "Starting…"}</span>
        {stage?.p && stage.p.total > 0 && (
          <span className="text-muted-foreground tabular">
            {stage.p.label ? `${stage.p.label} · ` : ""}
            {stage.p.current}/{stage.p.total}
          </span>
        )}
        <Button size="xs" variant="outline" className="ml-auto" onClick={() => cancel.mutate(id)}>
          <Square className="size-3" /> Stop
        </Button>
      </div>
      <p className="text-xs text-muted-foreground">Running on your local model — follow each step in the NLP pipeline panel.</p>
      <Skeleton className="h-3 w-4/5" />
      <Skeleton className="h-3 w-3/5" />
      <Skeleton className="h-3 w-2/3" />
    </div>
  );
}

/** Resolves the latest analysis of a kind into empty / running / failed / result states. */
export function AnalysisGate<R>({ kind, emptyIcon, emptyTitle, emptyDescription, children }: Props<R>) {
  const stored = useAnalysisStore((s) => s.lastByKind[kind]);
  // Fall back to the newest stored run so results survive cleared browser storage / a different browser.
  const { data: history } = useAnalysisHistory(kind, 5);
  const id = stored ?? history?.[0]?.id ?? null;
  const { data, isLoading, error, refetch } = useAnalysis<R>(id);

  if (!id) return <EmptyState icon={emptyIcon} title={emptyTitle} description={emptyDescription} className="rounded-lg border border-dashed" />;
  if (isLoading) return <Skeleton className="h-48" />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!data) return null;
  if (data.status === "queued" || data.status === "running") return <Running id={id} />;
  if (data.status === "failed")
    return <ErrorState error={data.error ?? new Error("The analysis failed.")} title="Analysis failed" />;
  if (data.status === "cancelled")
    return <EmptyState icon={emptyIcon} title="Analysis stopped" description="You stopped this run before it finished. Start it again when ready." className="rounded-lg border border-dashed" />;
  if (!data.result) return null;
  return <>{children(data.result, data)}</>;
}

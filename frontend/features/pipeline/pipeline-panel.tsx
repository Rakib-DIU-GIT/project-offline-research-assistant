"use client";

import { useMemo, useState } from "react";
import { Activity, Square, X } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { useAnalysis, useCancelAnalysis } from "@/hooks/use-analysis";
import { useDocuments } from "@/hooks/use-documents";
import { STAGE_ORDER } from "@/lib/config";
import { stageApplies, type PipelineStatus } from "@/lib/pipeline";
import { formatDuration } from "@/lib/utils";
import { useAnalysisStore } from "@/stores/analysis-store";
import { usePipelineStore } from "@/stores/pipeline-store";
import type { StageId } from "@/types/api";
import { analysisLabel, JobSwitcher } from "./job-switcher";
import { StageRow } from "./stage-row";
import { useElapsed } from "./use-elapsed";

const STATUS_BADGE: Record<PipelineStatus, { label: string; variant: "secondary" | "brand" | "success" | "destructive" | "warning" }> = {
  idle: { label: "Idle", variant: "secondary" },
  queued: { label: "Queued", variant: "secondary" },
  running: { label: "Running", variant: "brand" },
  completed: { label: "Completed", variant: "success" },
  failed: { label: "Failed", variant: "destructive" },
  cancelled: { label: "Cancelled", variant: "warning" },
};

export function PipelinePanel({ onClose }: { onClose?: () => void }) {
  const state = usePipelineStore((s) => s.state);
  const activeId = useAnalysisStore((s) => s.activeAnalysisId);
  const { data: analysis } = useAnalysis(activeId);
  const { documents } = useDocuments();
  const cancel = useCancelAnalysis();
  const [toggled, setToggled] = useState<{ id: string | null; map: Partial<Record<StageId, boolean>> }>({ id: null, map: {} });

  const kind = state.kind ?? analysis?.kind ?? null;
  const running = state.status === "running";
  const live = useElapsed(state.startedAt, running);
  const total = running ? live : state.elapsedMs;

  // Stage that currently deserves attention: the running one, otherwise the last one that produced details.
  const focus = useMemo<StageId | null>(() => {
    let running: StageId | null = null;
    let lastDone: StageId | null = null;
    for (const id of STAGE_ORDER) {
      const s = state.stages[id].status;
      if (s === "running") running = id;
      if (s === "completed" && id !== "completed") lastDone = id;
    }
    return running ?? lastDone;
  }, [state.stages]);

  const userMap = toggled.id === state.analysisId ? toggled.map : {};
  const onToggle = (id: StageId) => {
    const current = userMap[id] ?? id === focus;
    setToggled({ id: state.analysisId, map: { ...userMap, [id]: !current } });
  };

  const titles = useMemo(() => new Map(documents.map((d) => [d.id, d.title])), [documents]);
  const applicable = STAGE_ORDER.filter((id) => stageApplies(kind, id));
  const doneCount = applicable.filter((id) => ["completed", "reused", "skipped"].includes(state.stages[id].status)).length;
  const pct = (doneCount / applicable.length) * 100;
  const badge = STATUS_BADGE[state.status === "idle" && activeId ? "queued" : state.status];

  return (
    <div className="flex h-full min-h-0 flex-col bg-background">
      <header className="shrink-0 space-y-2 border-b px-3.5 py-2.5">
        <div className="flex items-center gap-2">
          <Activity className="size-4 text-brand" />
          <h2 className="text-sm font-medium">NLP pipeline</h2>
          <Badge variant={badge.variant} className="ml-1">
            {state.status === "idle" && activeId ? "Connecting" : badge.label}
          </Badge>
          <span className="ml-auto font-mono text-xs text-muted-foreground tabular" aria-label="Elapsed time">
            {total != null ? formatDuration(total) : "—"}
          </span>
          {onClose && (
            <Button variant="ghost" size="icon-xs" onClick={onClose} aria-label="Close pipeline panel">
              <X />
            </Button>
          )}
        </div>
        <JobSwitcher />
        {analysis && (
          <p className="truncate text-[11px] text-muted-foreground" title={analysisLabel(analysis, titles)}>
            {analysis.kind === "chat" && analysis.query ? analysis.query : analysisLabel(analysis, titles)}
          </p>
        )}
        <div className="flex items-center gap-2">
          <Progress value={state.status === "idle" ? 0 : pct} className="h-1" />
          {running && activeId && (
            <Button size="xs" variant="outline" onClick={() => cancel.mutate(activeId)} disabled={cancel.isPending}>
              <Square className="size-3" /> Stop
            </Button>
          )}
        </div>
      </header>

      <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-3.5 py-3">
        {!activeId && (
          <p className="mb-3 rounded-md border border-dashed p-2.5 text-xs text-muted-foreground">
            Upload a paper or start an analysis. Every stage below lights up from real backend events — nothing here is simulated.
          </p>
        )}
        {state.error && (
          <p role="alert" className="mb-3 rounded-md border border-destructive/30 bg-destructive-soft p-2.5 text-xs text-destructive">
            {state.error.message}
          </p>
        )}
        <ol aria-label="Pipeline stages">
          {STAGE_ORDER.map((id, i) => (
            <StageRow
              key={id}
              id={id}
              view={state.stages[id]}
              nextStatus={state.stages[STAGE_ORDER[i + 1]]?.status}
              last={i === STAGE_ORDER.length - 1}
              applicable={stageApplies(kind, id)}
              open={userMap[id] ?? id === focus}
              tokenText={id === "generation" ? state.tokenText : ""}
              onToggle={onToggle}
            />
          ))}
        </ol>
      </div>
    </div>
  );
}

import { STAGE_ORDER } from "@/lib/config";
import type { AnalysisEvent, AnalysisKind, AnalysisStatus, ApiErrorBody, StageId, StageStatus } from "@/types/api";

export interface StageProgress {
  current: number;
  total: number;
  label?: string;
}

export interface StageView {
  status: StageStatus;
  startedAt: string | null;
  elapsedMs: number | null;
  meta: Record<string, unknown>;
  /** Latest progress event payload (live, honest per-batch / per-step counters). */
  progress: StageProgress | null;
  /** Merged extra fields from progress events (e.g. latest sub-query and hit count). */
  live: Record<string, unknown>;
}

export type PipelineStatus = AnalysisStatus | "idle";

export interface PipelineState {
  analysisId: string | null;
  kind: AnalysisKind | null;
  status: PipelineStatus;
  stages: Record<StageId, StageView>;
  tokenText: string;
  startedAt: string | null;
  elapsedMs: number | null;
  error: ApiErrorBody | null;
  lastSeq: number;
}

function emptyStage(): StageView {
  return { status: "pending", startedAt: null, elapsedMs: null, meta: {}, progress: null, live: {} };
}

export function initialPipelineState(analysisId: string | null = null): PipelineState {
  const stages = {} as Record<StageId, StageView>;
  for (const id of STAGE_ORDER) stages[id] = emptyStage();
  return {
    analysisId,
    kind: null,
    status: "idle",
    stages,
    tokenText: "",
    startedAt: null,
    elapsedMs: null,
    error: null,
    lastSeq: 0,
  };
}

function patchStage(state: PipelineState, id: StageId, patch: Partial<StageView>): PipelineState {
  return { ...state, stages: { ...state.stages, [id]: { ...state.stages[id], ...patch } } };
}

const TERMINAL = new Set(["analysis.completed", "analysis.failed", "analysis.cancelled"]);
export const isTerminalEvent = (e: Pick<AnalysisEvent, "type">) => TERMINAL.has(e.type);

/** Pure reducer: folds one backend event into the visual pipeline state. */
export function applyEvent(state: PipelineState, event: AnalysisEvent): PipelineState {
  if (event.analysis_id !== state.analysisId || event.seq <= state.lastSeq) return state;
  let next: PipelineState = { ...state, lastSeq: event.seq };
  const stage = event.stage;

  switch (event.type) {
    case "analysis.started":
      return {
        ...next,
        status: "running",
        kind: (event.data.kind as AnalysisKind) ?? next.kind,
        startedAt: event.ts,
      };
    case "stage.started":
      return stage
        ? patchStage(next, stage, { status: "running", startedAt: event.ts, progress: null, live: {} })
        : next;
    case "stage.progress": {
      if (!stage) return next;
      const cur = next.stages[stage];
      const { current, total, label, ...rest } = event.data as Record<string, unknown> & StageProgress;
      return patchStage(next, stage, {
        status: cur.status === "pending" ? "running" : cur.status,
        startedAt: cur.startedAt ?? event.ts,
        progress: { current: Number(current) || 0, total: Number(total) || 0, label: label as string | undefined },
        live: { ...cur.live, ...rest },
      });
    }
    case "stage.completed":
      return stage
        ? patchStage(next, stage, {
            status: "completed",
            elapsedMs: event.elapsed_ms ?? null,
            meta: event.data,
            progress: next.stages[stage].progress
              ? { ...next.stages[stage].progress!, current: next.stages[stage].progress!.total }
              : null,
          })
        : next;
    case "stage.reused":
      return stage ? patchStage(next, stage, { status: "reused", elapsedMs: event.elapsed_ms ?? null, meta: event.data }) : next;
    case "stage.skipped":
      return stage ? patchStage(next, stage, { status: "skipped", meta: event.data }) : next;
    case "stage.failed":
      return stage
        ? patchStage(next, stage, { status: "failed", elapsedMs: event.elapsed_ms ?? null, meta: event.data })
        : next;
    case "token":
      return { ...next, tokenText: next.tokenText + String(event.data.text ?? "") };
    case "analysis.completed": {
      next = patchStage(next, "completed", {
        status: "completed",
        meta: event.data,
        elapsedMs: (event.data.elapsed_ms as number | undefined) ?? event.elapsed_ms ?? null,
      });
      return {
        ...next,
        status: "completed",
        elapsedMs: (event.data.elapsed_ms as number | undefined) ?? event.elapsed_ms ?? null,
      };
    }
    case "analysis.failed":
    case "analysis.cancelled": {
      const stages = { ...next.stages };
      for (const id of STAGE_ORDER) {
        if (stages[id].status === "running") stages[id] = { ...stages[id], status: "failed" };
      }
      return {
        ...next,
        stages,
        status: event.type === "analysis.failed" ? "failed" : "cancelled",
        elapsedMs: event.elapsed_ms ?? (event.data.elapsed_ms as number | undefined) ?? null,
        error: (event.data.error as ApiErrorBody | undefined) ?? null,
      };
    }
    default:
      return next;
  }
}

export function applyEvents(state: PipelineState, events: AnalysisEvent[]): PipelineState {
  return events.reduce(applyEvent, state);
}

/** Whether a stage belongs to the kind of run being displayed. */
export function stageApplies(kind: AnalysisKind | null, stage: StageId): boolean {
  if (kind === "ingest") return !["retrieval", "context", "generation", "validation"].includes(stage);
  return true;
}

export function meta<T>(view: StageView): Partial<T> {
  return view.meta as Partial<T>;
}

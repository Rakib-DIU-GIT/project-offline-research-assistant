import { create } from "zustand";
import { applyEvents, initialPipelineState, type PipelineState } from "@/lib/pipeline";
import type { AnalysisEvent } from "@/types/api";

interface PipelineStore {
  state: PipelineState;
  /** Point the visualisation at an analysis; resets all stage state (events are replayed by the backend). */
  attach: (analysisId: string | null) => void;
  push: (events: AnalysisEvent[]) => void;
}

export const usePipelineStore = create<PipelineStore>((set) => ({
  state: initialPipelineState(),
  attach: (analysisId) => set({ state: initialPipelineState(analysisId) }),
  push: (events) => set((s) => ({ state: applyEvents(s.state, events) })),
}));

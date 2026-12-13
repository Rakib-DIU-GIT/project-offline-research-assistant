"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { analysisApi } from "@/services/analysis";
import { isTerminalEvent } from "@/lib/pipeline";
import { syncTerminalAnalysis } from "@/lib/analysis-sync";
import { useAnalysisStore } from "@/stores/analysis-store";
import { usePipelineStore } from "@/stores/pipeline-store";
import type { AnalysisEvent } from "@/types/api";

const FLUSH_MS = 40;

/**
 * Subscribes to the backend SSE stream of the active analysis and folds the real events into the pipeline store.
 * Mounted once in the app shell so a run keeps streaming while the user navigates between pages.
 * Events are micro-batched so token floods do not cause a re-render per token.
 */
export function usePipelineStream() {
  const queryClient = useQueryClient();
  const activeId = useAnalysisStore((s) => s.activeAnalysisId);

  useEffect(() => {
    const { attach, push } = usePipelineStore.getState();
    attach(activeId);
    if (!activeId || typeof EventSource === "undefined") return;

    const source = new EventSource(analysisApi.eventsUrl(activeId));
    let buffer: AnalysisEvent[] = [];
    let timer: ReturnType<typeof setTimeout> | null = null;
    let finished = false;

    const flush = () => {
      timer = null;
      if (buffer.length) {
        push(buffer);
        buffer = [];
      }
    };

    source.onmessage = (msg) => {
      let event: AnalysisEvent;
      try {
        event = JSON.parse(msg.data) as AnalysisEvent;
      } catch {
        return;
      }
      buffer.push(event);
      if (isTerminalEvent(event)) {
        finished = true;
        if (timer) clearTimeout(timer);
        flush();
        source.close();
        void syncTerminalAnalysis(queryClient, activeId);
        if (event.type === "analysis.failed") {
          const err = event.data.error as { message?: string } | undefined;
          toast.error("Analysis failed", { description: err?.message });
        }
        return;
      }
      timer ??= setTimeout(flush, FLUSH_MS);
    };

    source.onerror = () => {
      // EventSource reconnects automatically (resuming with Last-Event-ID); stop only once the run is over.
      if (finished) source.close();
    };

    return () => {
      finished = true;
      if (timer) clearTimeout(timer);
      source.close();
    };
  }, [activeId, queryClient]);
}

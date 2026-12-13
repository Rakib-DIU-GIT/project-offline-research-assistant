"use client";

import { useEffect } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { analysisApi } from "@/services/analysis";
import { syncTerminalAnalysis } from "@/lib/analysis-sync";
import { useAnalysisStore } from "@/stores/analysis-store";
import { useChatStore } from "@/stores/chat-store";

/**
 * After a page reload, chat turns may still be "pending" for runs that finished (or were lost) while the page was closed.
 * Re-check each once: finished runs are folded in, running ones get re-attached to the live pipeline.
 */
export function ReconcileChat() {
  const queryClient = useQueryClient();
  useEffect(() => {
    let cancelled = false;
    // wait one tick so persisted stores have rehydrated
    const t = setTimeout(async () => {
      const pending = useChatStore.getState().messages.filter((m) => m.status === "pending" && m.analysisId);
      for (const m of pending) {
        try {
          const a = await analysisApi.get(m.analysisId as string);
          if (cancelled) return;
          if (a.status === "running" || a.status === "queued") useAnalysisStore.getState().setActive(a.id);
          else await syncTerminalAnalysis(queryClient, a.id);
        } catch {
          useChatStore.setState((s) => ({
            messages: s.messages.map((x) => (x.id === m.id ? { ...x, status: "error", error: "This answer is no longer available." } : x)),
          }));
        }
      }
    }, 300);
    return () => {
      cancelled = true;
      clearTimeout(t);
    };
  }, [queryClient]);
  return null;
}

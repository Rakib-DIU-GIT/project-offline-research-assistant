"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { useQuery } from "@/lib/use-query";
import { qk } from "@/lib/query-keys";
import { clearLocalState } from "@/lib/workspace-reset";
import { errorMessage } from "@/services/api";
import { workspaceApi } from "@/services/workspace";
import { useDocumentsStore } from "@/stores/documents-store";
import type { AnalysisKind } from "@/types/api";

export function useWorkspaceSummary(enabled = true) {
  return useQuery({ queryKey: qk.workspace, queryFn: workspaceApi.summary, enabled, staleTime: 0 });
}

function useRefreshAll() {
  const qc = useQueryClient();
  return () =>
    Promise.all([
      qc.invalidateQueries({ queryKey: qk.documents }),
      qc.invalidateQueries({ queryKey: qk.analysisRoot }),
      qc.invalidateQueries({ queryKey: qk.system }),
      qc.invalidateQueries({ queryKey: qk.workspace }),
      qc.invalidateQueries({ queryKey: ["evaluation"] }),
      qc.removeQueries({ queryKey: ["analysis"] }),
      qc.removeQueries({ queryKey: ["citation"] }),
    ]);
}

/** Delete several papers at once (selected rows). Failures are reported, successes still apply. */
export function useBulkDeleteDocuments() {
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: workspaceApi.bulkDeleteDocuments,
    onSuccess: async ({ deleted, failed }) => {
      useDocumentsStore.setState((s) => ({ selectedIds: s.selectedIds.filter((id) => !deleted.includes(id)) }));
      await refresh();
      if (failed.length) toast.warning(`${deleted.length} removed, ${failed.length} could not be removed`);
      else toast.success(`${deleted.length} paper${deleted.length === 1 ? "" : "s"} removed`);
    },
    onError: (e) => toast.error("Could not remove papers", { description: errorMessage(e) }),
  });
}

export function useClearHistory() {
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: (kind?: Exclude<AnalysisKind, "ingest">) => workspaceApi.clearAnalyses(kind),
    onSuccess: async ({ deleted }) => {
      clearLocalState({ documents: false, analyses: true, chat: false });
      await refresh();
      toast.success(deleted ? `${deleted} analys${deleted === 1 ? "is" : "es"} cleared` : "History was already empty");
    },
    onError: (e) => toast.error("Could not clear history", { description: errorMessage(e) }),
  });
}

export interface ResetChoice {
  documents: boolean;
  analyses: boolean;
  chat: boolean;
  evaluation: boolean;
}

/** "Start a new research": clear the chosen parts of the workspace on the backend, then the matching browser state. */
export function useResetWorkspace() {
  const refresh = useRefreshAll();
  return useMutation({
    mutationFn: ({ documents, analyses, evaluation }: ResetChoice) =>
      // chat lives only in this browser; it is cleared locally below
      documents || analyses || evaluation ? workspaceApi.reset({ documents, analyses, evaluation }) : Promise.resolve(null),
    onSuccess: async (res, choice) => {
      clearLocalState(choice);
      await refresh();
      const parts = [
        res?.documents_deleted ? `${res.documents_deleted} paper${res.documents_deleted === 1 ? "" : "s"}` : null,
        res?.analyses_deleted ? `${res.analyses_deleted} analys${res.analyses_deleted === 1 ? "is" : "es"}` : null,
        res?.evaluation_runs_deleted ? `${res.evaluation_runs_deleted} evaluation run${res.evaluation_runs_deleted === 1 ? "" : "s"}` : null,
        choice.chat ? "chat" : null,
      ].filter(Boolean);
      toast.success("Workspace cleared", { description: parts.length ? `Removed ${parts.join(", ")}.` : "Nothing needed removing." });
    },
    onError: (e) => toast.error("Could not clear the workspace", { description: errorMessage(e) }),
  });
}

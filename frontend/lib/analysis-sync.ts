import type { QueryClient } from "@tanstack/react-query";
import { analysisApi } from "@/services/analysis";
import { qk } from "@/lib/query-keys";
import { useChatStore } from "@/stores/chat-store";

/** Called once an analysis reached a terminal state: refresh caches and fold results into feature stores. */
export async function syncTerminalAnalysis(queryClient: QueryClient, analysisId: string) {
  try {
    const analysis = await analysisApi.get(analysisId);
    queryClient.setQueryData(qk.analysis(analysisId), analysis);
    useChatStore.getState().finalize(analysis);
  } catch {
    /* the analysis may have been deleted meanwhile */
  }
  await Promise.all([
    queryClient.invalidateQueries({ queryKey: qk.documents }),
    queryClient.invalidateQueries({ queryKey: qk.analysisRoot }),
    queryClient.invalidateQueries({ queryKey: qk.system }),
    queryClient.invalidateQueries({ queryKey: ["evaluation"] }),
  ]);
}

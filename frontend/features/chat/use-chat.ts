"use client";

import { useMutation, useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { analysisApi } from "@/services/analysis";
import { errorMessage } from "@/services/api";
import { qk } from "@/lib/query-keys";
import { chatHistory, useChatStore } from "@/stores/chat-store";
import { useAnalysisStore } from "@/stores/analysis-store";
import { useSettingsStore } from "@/stores/settings-store";

export function useSendChat() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: async ({ query, documentIds }: { query: string; documentIds?: string[] }) => {
      const history = chatHistory(useChatStore.getState().messages);
      const topK = useSettingsStore.getState().topK ?? undefined;
      const { analysis_id } = await analysisApi.chat({ query, document_ids: documentIds, top_k: topK, history });
      return { analysis_id, query };
    },
    onSuccess: ({ analysis_id, query }) => {
      useChatStore.getState().addTurn(query, analysis_id);
      useAnalysisStore.getState().track("chat", analysis_id);
      void qc.invalidateQueries({ queryKey: qk.analysisRoot });
    },
    onError: (e) => toast.error("Could not send question", { description: errorMessage(e) }),
  });
}

import { useAnalysisStore } from "@/stores/analysis-store";
import { useChatStore } from "@/stores/chat-store";
import { useDocumentsStore } from "@/stores/documents-store";
import { usePipelineStore } from "@/stores/pipeline-store";
import { useUploadStore } from "@/stores/upload-store";

export interface LocalClearOptions {
  documents: boolean;
  analyses: boolean;
  chat: boolean;
}

/** Drop browser-side state that refers to data the backend just deleted, so nothing stale is shown. */
export function clearLocalState({ documents, analyses, chat }: LocalClearOptions) {
  if (documents) {
    useDocumentsStore.getState().clear();
    useUploadStore.setState({ items: [] });
  }
  if (analyses || documents) {
    // ingestion runs disappear with their papers; any analysis reference may now be dangling
    useAnalysisStore.setState({ activeAnalysisId: null, lastByKind: {} });
    usePipelineStore.getState().attach(null);
  }
  // chat answers cite papers that no longer exist once documents are gone; keeping them would show dead citations
  if (chat || documents) useChatStore.getState().clear();
}

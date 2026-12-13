import { useAnalysisStore } from "./analysis-store";
import { useChatStore } from "./chat-store";
import { useDocumentsStore } from "./documents-store";
import { useSettingsStore } from "./settings-store";
import { useUiStore } from "./ui-store";

/** Persisted stores use skipHydration so server and first client render match; hydrate after mount. */
export async function hydrateStores() {
  await Promise.all([
    useAnalysisStore.persist.rehydrate(),
    useChatStore.persist.rehydrate(),
    useDocumentsStore.persist.rehydrate(),
    useSettingsStore.persist.rehydrate(),
    useUiStore.persist.rehydrate(),
  ]);
}

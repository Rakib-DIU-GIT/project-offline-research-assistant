import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

interface DocumentsStore {
  /** Ids of papers the user selected for analysis. Only ids — documents themselves live in the query cache. */
  selectedIds: string[];
  toggle: (id: string) => void;
  setSelected: (ids: string[]) => void;
  clear: () => void;
  /** Drop ids that no longer exist or are not ready (after delete / reprocess / failure). */
  prune: (validIds: string[]) => void;
}

export const useDocumentsStore = create<DocumentsStore>()(
  persist(
    (set) => ({
      selectedIds: [],
      toggle: (id) =>
        set((s) => ({
          selectedIds: s.selectedIds.includes(id) ? s.selectedIds.filter((x) => x !== id) : [...s.selectedIds, id],
        })),
      setSelected: (ids) => set({ selectedIds: Array.from(new Set(ids)) }),
      clear: () => set({ selectedIds: [] }),
      prune: (validIds) =>
        set((s) => {
          const valid = new Set(validIds);
          const next = s.selectedIds.filter((id) => valid.has(id));
          return next.length === s.selectedIds.length ? s : { selectedIds: next };
        }),
    }),
    { name: "ora:documents", storage: createJSONStorage(() => localStorage), skipHydration: true },
  ),
);

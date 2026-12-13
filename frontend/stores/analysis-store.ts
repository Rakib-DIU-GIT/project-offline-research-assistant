import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { AnalysisKind } from "@/types/api";

interface AnalysisStore {
  /** The analysis shown in the live pipeline panel. */
  activeAnalysisId: string | null;
  /** Most recent analysis id per kind, used by feature pages to show the latest result. */
  lastByKind: Partial<Record<AnalysisKind, string>>;
  setActive: (id: string | null) => void;
  /** Register a freshly started analysis: becomes the active run and the latest of its kind. */
  track: (kind: AnalysisKind, id: string) => void;
  /** Make a past analysis the current result for its kind (and show its pipeline). */
  open: (kind: AnalysisKind, id: string) => void;
  forget: (id: string) => void;
}

export const useAnalysisStore = create<AnalysisStore>()(
  persist(
    (set) => ({
      activeAnalysisId: null,
      lastByKind: {},
      setActive: (id) => set({ activeAnalysisId: id }),
      track: (kind, id) =>
        set((s) => ({
          activeAnalysisId: id,
          lastByKind: kind === "ingest" ? s.lastByKind : { ...s.lastByKind, [kind]: id },
        })),
      open: (kind, id) => set((s) => ({ activeAnalysisId: id, lastByKind: { ...s.lastByKind, [kind]: id } })),
      forget: (id) =>
        set((s) => ({
          activeAnalysisId: s.activeAnalysisId === id ? null : s.activeAnalysisId,
          lastByKind: Object.fromEntries(Object.entries(s.lastByKind).filter(([, v]) => v !== id)),
        })),
    }),
    { name: "ora:analysis", storage: createJSONStorage(() => localStorage), skipHydration: true },
  ),
);

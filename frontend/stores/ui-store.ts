import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { Citation } from "@/types/api";

interface UiStore {
  pipelineOpen: boolean;
  setPipelineOpen: (open: boolean) => void;
  togglePipeline: () => void;

  mobileNavOpen: boolean;
  setMobileNavOpen: (open: boolean) => void;
  mobilePipelineOpen: boolean;
  setMobilePipelineOpen: (open: boolean) => void;
  uploadDialogOpen: boolean;
  setUploadDialogOpen: (open: boolean) => void;
  resetDialogOpen: boolean;
  setResetDialogOpen: (open: boolean) => void;

  /** Citation currently shown in the drawer (transient). */
  activeCitation: Citation | null;
  openCitation: (citation: Citation) => void;
  closeCitation: () => void;
}

export const useUiStore = create<UiStore>()(
  persist(
    (set) => ({
      pipelineOpen: true,
      setPipelineOpen: (pipelineOpen) => set({ pipelineOpen }),
      togglePipeline: () => set((s) => ({ pipelineOpen: !s.pipelineOpen })),

      mobileNavOpen: false,
      setMobileNavOpen: (mobileNavOpen) => set({ mobileNavOpen }),
      mobilePipelineOpen: false,
      setMobilePipelineOpen: (mobilePipelineOpen) => set({ mobilePipelineOpen }),
      uploadDialogOpen: false,
      setUploadDialogOpen: (uploadDialogOpen) => set({ uploadDialogOpen }),
      resetDialogOpen: false,
      setResetDialogOpen: (resetDialogOpen) => set({ resetDialogOpen }),

      activeCitation: null,
      openCitation: (activeCitation) => set({ activeCitation }),
      closeCitation: () => set({ activeCitation: null }),
    }),
    {
      name: "ora:ui",
      storage: createJSONStorage(() => localStorage),
      partialize: (s) => ({ pipelineOpen: s.pipelineOpen }),
      skipHydration: true,
    },
  ),
);

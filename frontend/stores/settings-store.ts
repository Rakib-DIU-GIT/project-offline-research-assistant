import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";

interface SettingsStore {
  /** Overrides the backend default number of retrieved chunks for chat; null = backend default. */
  topK: number | null;
  setTopK: (k: number | null) => void;
}

export const useSettingsStore = create<SettingsStore>()(
  persist(
    (set) => ({ topK: null, setTopK: (topK) => set({ topK }) }),
    { name: "ora:settings", storage: createJSONStorage(() => localStorage), skipHydration: true },
  ),
);

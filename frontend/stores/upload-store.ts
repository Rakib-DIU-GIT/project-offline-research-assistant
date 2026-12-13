import { create } from "zustand";

export type UploadPhase = "uploading" | "accepted" | "duplicate" | "rejected" | "failed";

export interface UploadItem {
  id: string;
  filename: string;
  size: number;
  phase: UploadPhase;
  /** 0–1 byte-level upload progress */
  progress: number;
  documentId?: string;
  message?: string;
}

interface UploadStore {
  items: UploadItem[];
  add: (items: UploadItem[]) => void;
  patch: (ids: string[], patch: Partial<UploadItem>) => void;
  update: (id: string, patch: Partial<UploadItem>) => void;
  dismiss: (id: string) => void;
  clearFinished: () => void;
}

/** Holds upload *metadata* only. File objects never enter global state. */
export const useUploadStore = create<UploadStore>((set) => ({
  items: [],
  add: (items) => set((s) => ({ items: [...items, ...s.items] })),
  patch: (ids, patch) => set((s) => ({ items: s.items.map((i) => (ids.includes(i.id) ? { ...i, ...patch } : i)) })),
  update: (id, patch) => set((s) => ({ items: s.items.map((i) => (i.id === id ? { ...i, ...patch } : i)) })),
  dismiss: (id) => set((s) => ({ items: s.items.filter((i) => i.id !== id) })),
  clearFinished: () => set((s) => ({ items: s.items.filter((i) => i.phase === "uploading") })),
}));

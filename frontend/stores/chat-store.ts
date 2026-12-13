import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import type { Analysis, ChatResult, CitationMap } from "@/types/api";

export type ChatStatus = "pending" | "done" | "error" | "cancelled";

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  status: ChatStatus;
  /** Analysis that produced / is producing this assistant message. */
  analysisId?: string;
  citations?: CitationMap;
  sufficientEvidence?: boolean;
  error?: string;
  createdAt: number;
}

interface ChatStore {
  messages: ChatMessage[];
  addTurn: (query: string, analysisId: string) => void;
  /** Fold a finished analysis into the matching pending assistant message. */
  finalize: (analysis: Analysis) => void;
  clear: () => void;
}

let counter = 0;
const nextId = (p: string) => `${p}-${Date.now().toString(36)}-${(counter++).toString(36)}`;

export const useChatStore = create<ChatStore>()(
  persist(
    (set) => ({
      messages: [],
      addTurn: (query, analysisId) =>
        set((s) => ({
          messages: [
            ...s.messages,
            { id: nextId("u"), role: "user", content: query, status: "done", createdAt: Date.now() },
            { id: nextId("a"), role: "assistant", content: "", status: "pending", analysisId, createdAt: Date.now() },
          ],
        })),
      finalize: (analysis) =>
        set((s) => ({
          messages: s.messages.map((m) => {
            if (m.analysisId !== analysis.id || m.status !== "pending") return m;
            if (analysis.status === "completed" && analysis.result) {
              const r = analysis.result as ChatResult;
              return {
                ...m,
                status: "done",
                content: r.answer,
                citations: r.citations,
                sufficientEvidence: r.sufficient_evidence,
              };
            }
            if (analysis.status === "cancelled") return { ...m, status: "cancelled", content: "Stopped." };
            return {
              ...m,
              status: "error",
              error: analysis.error?.message ?? "The analysis did not complete.",
            };
          }),
        })),
      clear: () => set({ messages: [] }),
    }),
    { name: "ora:chat", storage: createJSONStorage(() => localStorage), skipHydration: true },
  ),
);

/** Prior turns to send as conversation context (completed turns only, last few). */
export function chatHistory(messages: ChatMessage[], maxTurns = 4) {
  return messages
    .filter((m) => m.status === "done" && m.content)
    .slice(-maxTurns * 2)
    .map((m) => ({ role: m.role, content: m.content }));
}

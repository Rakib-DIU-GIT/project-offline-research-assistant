import { beforeEach, describe, expect, it } from "vitest";
import { useDocumentsStore } from "./documents-store";
import { useAnalysisStore } from "./analysis-store";
import { useChatStore, chatHistory } from "./chat-store";
import { useUploadStore } from "./upload-store";
import { usePipelineStore } from "./pipeline-store";
import { ev, resetSeq } from "@/tests/fixtures";
import type { Analysis } from "@/types/api";

beforeEach(() => {
  resetSeq();
  localStorage.clear();
  useDocumentsStore.setState({ selectedIds: [] });
  useAnalysisStore.setState({ activeAnalysisId: null, lastByKind: {} });
  useChatStore.setState({ messages: [] });
  useUploadStore.setState({ items: [] });
  usePipelineStore.getState().attach(null);
});

describe("documents store", () => {
  it("toggles ids and de-duplicates setSelected", () => {
    const s = useDocumentsStore.getState();
    s.toggle("a");
    s.toggle("b");
    s.toggle("a");
    expect(useDocumentsStore.getState().selectedIds).toEqual(["b"]);
    s.setSelected(["x", "x", "y"]);
    expect(useDocumentsStore.getState().selectedIds).toEqual(["x", "y"]);
  });

  it("prune drops ids that disappeared (delete / reprocess / failure) and keeps state identity when nothing changes", () => {
    useDocumentsStore.setState({ selectedIds: ["a", "b", "c"] });
    useDocumentsStore.getState().prune(["a", "c"]);
    expect(useDocumentsStore.getState().selectedIds).toEqual(["a", "c"]);
    const before = useDocumentsStore.getState();
    before.prune(["a", "c", "z"]);
    expect(useDocumentsStore.getState()).toBe(before);
  });
});

describe("analysis store", () => {
  it("track makes a run active and latest for its kind, except ingestion runs", () => {
    const s = useAnalysisStore.getState();
    s.track("chat", "c1");
    s.track("ingest", "i1");
    const st = useAnalysisStore.getState();
    expect(st.activeAnalysisId).toBe("i1");
    expect(st.lastByKind).toEqual({ chat: "c1" });
  });

  it("forget clears references to a deleted analysis", () => {
    const s = useAnalysisStore.getState();
    s.track("comparison", "x");
    s.forget("x");
    expect(useAnalysisStore.getState().activeAnalysisId).toBeNull();
    expect(useAnalysisStore.getState().lastByKind.comparison).toBeUndefined();
  });
});

describe("chat store", () => {
  const completed = (over: Partial<Analysis> = {}): Analysis => ({
    id: "a1",
    kind: "chat",
    status: "completed",
    document_ids: [],
    query: "q",
    options: {},
    created_at: "",
    started_at: null,
    finished_at: null,
    elapsed_ms: 1,
    error: null,
    stages: [],
    result: {
      answer: "Answer [S1]",
      sufficient_evidence: true,
      citations: { S1: { id: 1 } },
      retrieved: 1,
      validation: {},
    },
    ...over,
  });

  it("adds a user turn plus a pending assistant message and finalizes it from the result", () => {
    useChatStore.getState().addTurn("What datasets?", "a1");
    const [user, assistant] = useChatStore.getState().messages;
    expect(user).toMatchObject({ role: "user", content: "What datasets?" });
    expect(assistant).toMatchObject({ role: "assistant", status: "pending", analysisId: "a1" });

    useChatStore.getState().finalize(completed());
    expect(useChatStore.getState().messages[1]).toMatchObject({ status: "done", content: "Answer [S1]", sufficientEvidence: true });
  });

  it("marks failed and cancelled runs without inventing content", () => {
    useChatStore.getState().addTurn("q", "a1");
    useChatStore.getState().finalize(completed({ status: "failed", result: null, error: { code: "llm_unavailable", message: "Ollama is not running" } }));
    expect(useChatStore.getState().messages[1]).toMatchObject({ status: "error", error: "Ollama is not running", content: "" });
  });

  it("only sends completed turns as history", () => {
    useChatStore.getState().addTurn("q1", "a1");
    useChatStore.getState().finalize(completed());
    useChatStore.getState().addTurn("q2", "a2");
    expect(chatHistory(useChatStore.getState().messages)).toEqual([
      { role: "user", content: "q1" },
      { role: "assistant", content: "Answer [S1]" },
      { role: "user", content: "q2" },
    ]);
  });
});

describe("upload store", () => {
  it("keeps metadata only and clears finished items", () => {
    const s = useUploadStore.getState();
    s.add([
      { id: "1", filename: "a.pdf", size: 10, phase: "uploading", progress: 0 },
      { id: "2", filename: "b.pdf", size: 10, phase: "rejected", progress: 0, message: "bad" },
    ]);
    s.patch(["1"], { progress: 0.5 });
    expect(useUploadStore.getState().items.find((i) => i.id === "1")?.progress).toBe(0.5);
    s.clearFinished();
    expect(useUploadStore.getState().items.map((i) => i.id)).toEqual(["1"]);
  });
});

describe("pipeline store", () => {
  it("attach resets state and push folds events", () => {
    usePipelineStore.getState().attach("a1");
    usePipelineStore.getState().push([ev("stage.started", "chunking")]);
    expect(usePipelineStore.getState().state.stages.chunking.status).toBe("running");
    usePipelineStore.getState().attach("a2");
    expect(usePipelineStore.getState().state.stages.chunking.status).toBe("pending");
  });
});

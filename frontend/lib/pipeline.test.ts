import { beforeEach, describe, expect, it } from "vitest";
import { applyEvent, applyEvents, initialPipelineState, isTerminalEvent, stageApplies } from "./pipeline";
import { ev, resetSeq } from "@/tests/fixtures";

beforeEach(resetSeq);
const fresh = () => initialPipelineState("a1");

describe("pipeline reducer", () => {
  it("starts with all 12 stages pending", () => {
    const s = fresh();
    expect(Object.keys(s.stages)).toHaveLength(12);
    expect(Object.values(s.stages).every((v) => v.status === "pending")).toBe(true);
  });

  it("walks a stage from started to completed with real metadata and timing", () => {
    const s = applyEvents(fresh(), [
      ev("analysis.started", undefined, { kind: "ingest" }),
      ev("stage.started", "extraction"),
      ev("stage.completed", "extraction", { words: 4200, used_ocr: false }, { elapsed_ms: 310 }),
    ]);
    expect(s.status).toBe("running");
    expect(s.kind).toBe("ingest");
    expect(s.stages.extraction).toMatchObject({ status: "completed", elapsedMs: 310, meta: { words: 4200 } });
    expect(s.stages.cleaning.status).toBe("pending");
  });

  it("records progress counters and marks the stage running", () => {
    const s = applyEvents(fresh(), [
      ev("stage.started", "embedding"),
      ev("stage.progress", "embedding", { current: 32, total: 128, label: "batch 1" }),
    ]);
    expect(s.stages.embedding.status).toBe("running");
    expect(s.stages.embedding.progress).toEqual({ current: 32, total: 128, label: "batch 1" });
  });

  it("keeps extra progress fields (e.g. sub-query hits) in `live`", () => {
    const s = applyEvents(fresh(), [ev("stage.progress", "retrieval", { current: 1, total: 3, query: "limitations", hits: 5 })]);
    expect(s.stages.retrieval.live).toMatchObject({ query: "limitations", hits: 5 });
  });

  it("accumulates streamed tokens", () => {
    const s = applyEvents(fresh(), [ev("token", "generation", { text: "Hello" }), ev("token", "generation", { text: " world" })]);
    expect(s.tokenText).toBe("Hello world");
  });

  it("marks reused and skipped stages distinctly", () => {
    const s = applyEvents(fresh(), [
      ev("stage.reused", "chunking", { documents: 2 }),
      ev("stage.skipped", "generation", { reason: "insufficient_evidence" }),
    ]);
    expect(s.stages.chunking.status).toBe("reused");
    expect(s.stages.generation).toMatchObject({ status: "skipped", meta: { reason: "insufficient_evidence" } });
  });

  it("completes the run and the final stage", () => {
    const s = applyEvents(fresh(), [ev("analysis.completed", undefined, { elapsed_ms: 5400 })]);
    expect(s.status).toBe("completed");
    expect(s.elapsedMs).toBe(5400);
    expect(s.stages.completed.status).toBe("completed");
  });

  it("fails the running stage and keeps the error on analysis.failed", () => {
    const s = applyEvents(fresh(), [
      ev("stage.started", "generation"),
      ev("analysis.failed", undefined, { error: { code: "llm_unavailable", message: "Ollama is not running" } }),
    ]);
    expect(s.status).toBe("failed");
    expect(s.stages.generation.status).toBe("failed");
    expect(s.error?.code).toBe("llm_unavailable");
  });

  it("ignores duplicate / out-of-order seq numbers (SSE reconnects) and foreign analyses", () => {
    const a = ev("stage.started", "extraction");
    const once = applyEvent(fresh(), a);
    expect(applyEvent(once, a)).toBe(once);
    expect(applyEvent(fresh(), ev("stage.started", "cleaning", {}, { analysis_id: "other" })).stages.cleaning.status).toBe("pending");
  });

  it("detects terminal events and stage applicability", () => {
    expect(isTerminalEvent(ev("analysis.cancelled"))).toBe(true);
    expect(isTerminalEvent(ev("token"))).toBe(false);
    expect(stageApplies("ingest", "retrieval")).toBe(false);
    expect(stageApplies("ingest", "embedding")).toBe(true);
    expect(stageApplies("chat", "retrieval")).toBe(true);
  });
});

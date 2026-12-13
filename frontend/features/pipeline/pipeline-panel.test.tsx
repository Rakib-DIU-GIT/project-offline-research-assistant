import { beforeEach, describe, expect, it } from "vitest";
import { act, screen, within } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/server";
import { renderWithProviders } from "@/tests/utils";
import { ev, makeDoc, resetSeq } from "@/tests/fixtures";
import { usePipelineStore } from "@/stores/pipeline-store";
import { useAnalysisStore } from "@/stores/analysis-store";
import { PipelinePanel } from "./pipeline-panel";

const BASE = "http://localhost:8000";

beforeEach(() => {
  resetSeq();
  useAnalysisStore.setState({ activeAnalysisId: "a1", lastByKind: {} });
  usePipelineStore.getState().attach("a1");
  server.use(
    http.get(`${BASE}/api/analysis`, () => HttpResponse.json([])),
    http.get(`${BASE}/api/analysis/a1`, () => HttpResponse.json({ id: "a1", kind: "chat", status: "running", document_ids: ["doc1"], query: "What datasets were used?", stages: [], result: null })),
    http.get(`${BASE}/api/documents`, () => HttpResponse.json([makeDoc()])),
  );
});

const stage = (id: string) => document.querySelector(`[data-stage="${id}"]`) as HTMLElement;

describe("PipelinePanel", () => {
  it("renders all twelve stages as pending before any event arrives", () => {
    renderWithProviders(<PipelinePanel />);
    const items = within(screen.getByRole("list", { name: "Pipeline stages" })).getAllByRole("listitem");
    expect(items).toHaveLength(12);
    expect(items.every((i) => i.getAttribute("data-status") === "pending")).toBe(true);
    expect(screen.getByText("PDF Ingestion")).toBeInTheDocument();
    expect(screen.getByText("Citation Validation")).toBeInTheDocument();
  });

  it("reflects real backend events: running, completed, metadata and progress", () => {
    renderWithProviders(<PipelinePanel />);
    act(() => {
      usePipelineStore.getState().push([
        ev("analysis.started", undefined, { kind: "ingest" }),
        ev("stage.completed", "ingestion", { pages: 9, size_bytes: 120000 }, { elapsed_ms: 12 }),
        ev("stage.completed", "tokenization", { total_tokens: 8123, tokenizer: "bge", sample_tokens: ["atten", "##tion"] }, { elapsed_ms: 80 }),
        ev("stage.started", "embedding"),
        ev("stage.progress", "embedding", { current: 64, total: 128 }),
      ]);
    });
    expect(stage("ingestion").dataset.status).toBe("completed");
    expect(stage("embedding").dataset.status).toBe("running");
    expect(stage("chunking").dataset.status).toBe("pending");
    expect(within(stage("ingestion")).getByText("9 pages · 117 KB")).toBeInTheDocument();
    expect(within(stage("embedding")).getByText("64 / 128")).toBeInTheDocument();
    expect(screen.getByText("Running")).toBeInTheDocument();
  });

  it("shows retrieval similarity scores and which chunks were selected", () => {
    renderWithProviders(<PipelinePanel />);
    act(() => {
      usePipelineStore.getState().push([
        ev("analysis.started", undefined, { kind: "chat" }),
        ev("stage.completed", "retrieval", {
          num_queries: 1, top_k: 6, threshold: 0.35, num_candidates: 2, num_selected: 1, top_score: 0.71, insufficient_evidence: false,
          results: [
            { chunk_id: 1, document_id: "doc1", document_title: "Paper One", page: 4, section: "Results", score: 0.71, selected: true, snippet: "BLEU improved" },
            { chunk_id: 2, document_id: "doc1", document_title: "Paper One", page: 9, section: "Intro", score: 0.2, selected: false, snippet: "unrelated" },
          ],
        }, { elapsed_ms: 40 }),
      ]);
    });
    const retrieval = stage("retrieval");
    expect(within(retrieval).getByText("1/2 selected · top 0.71")).toBeInTheDocument();
    expect(within(retrieval).getByText("0.710")).toBeInTheDocument();
    expect(within(retrieval).getByText("0.200")).toBeInTheDocument();
  });

  it("marks ingestion stages as reused (not re-run) for query jobs and skipped generation honestly", () => {
    renderWithProviders(<PipelinePanel />);
    act(() => {
      usePipelineStore.getState().push([
        ev("analysis.started", undefined, { kind: "chat" }),
        ev("stage.reused", "chunking", { documents: 2, chunks: 80, tokens: 18000, index_vectors: 80, embedding_model: "bge-small" }),
        ev("stage.skipped", "generation", { reason: "insufficient_evidence" }),
      ]);
    });
    expect(stage("chunking").dataset.status).toBe("reused");
    expect(within(stage("chunking")).getByText(/Done at upload/)).toBeInTheDocument();
    expect(stage("generation").dataset.status).toBe("skipped");
    expect(within(stage("generation")).getByText(/insufficient evidence/)).toBeInTheDocument();
  });

  it("surfaces a failed run with the backend error message", () => {
    renderWithProviders(<PipelinePanel />);
    act(() => {
      usePipelineStore.getState().push([
        ev("analysis.started", undefined, { kind: "chat" }),
        ev("stage.started", "generation"),
        ev("analysis.failed", undefined, { error: { code: "llm_unavailable", message: "Ollama is not reachable at http://localhost:11434" } }),
      ]);
    });
    expect(screen.getByRole("alert")).toHaveTextContent("Ollama is not reachable");
    expect(stage("generation").dataset.status).toBe("failed");
    expect(screen.getAllByText("Failed").length).toBeGreaterThan(0);
  });
});

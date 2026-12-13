import { beforeEach, describe, expect, it } from "vitest";
import { act, screen } from "@testing-library/react";
import { http, HttpResponse } from "msw";
import { Telescope } from "lucide-react";
import { server } from "@/tests/server";
import { renderWithProviders } from "@/tests/utils";
import { ev, resetSeq } from "@/tests/fixtures";
import { useAnalysisStore } from "@/stores/analysis-store";
import { usePipelineStore } from "@/stores/pipeline-store";
import { AnalysisGate } from "./analysis-gate";

const BASE = "http://localhost:8000";
const base = { id: "a1", kind: "research_gaps", document_ids: [], query: null, options: {}, created_at: "", started_at: null, finished_at: null, elapsed_ms: null, error: null, stages: [], result: null };

beforeEach(() => {
  resetSeq();
  useAnalysisStore.setState({ activeAnalysisId: "a1", lastByKind: { research_gaps: "a1" } });
  usePipelineStore.getState().attach("a1");
});

const gate = () => (
  <AnalysisGate kind="research_gaps" emptyIcon={Telescope} emptyTitle="Nothing yet" emptyDescription="d">
    {(r: { n: number }) => <p>result {r.n}</p>}
  </AnalysisGate>
);

describe("AnalysisGate", () => {
  it("shows empty state with no analysis", () => {
    useAnalysisStore.setState({ lastByKind: {} });
    renderWithProviders(gate());
    expect(screen.getByText("Nothing yet")).toBeInTheDocument();
  });

  it("shows live stage progress while running without re-render loops", async () => {
    server.use(http.get(`${BASE}/api/analysis/a1`, () => HttpResponse.json({ ...base, status: "running" })));
    renderWithProviders(gate());
    expect(await screen.findByText("Starting…")).toBeInTheDocument();
    act(() => usePipelineStore.getState().push([ev("stage.started", "retrieval"), ev("stage.progress", "retrieval", { current: 2, total: 5, label: "limitations" })]));
    expect(screen.getByText("Semantic Retrieval")).toBeInTheDocument();
    expect(screen.getByText(/limitations · 2\/5/)).toBeInTheDocument();
  });

  it("renders the result when completed and an error when failed", async () => {
    server.use(http.get(`${BASE}/api/analysis/a1`, () => HttpResponse.json({ ...base, status: "completed", result: { n: 3 } })));
    const { unmount } = renderWithProviders(gate());
    expect(await screen.findByText("result 3")).toBeInTheDocument();
    unmount();
    server.use(http.get(`${BASE}/api/analysis/a1`, () => HttpResponse.json({ ...base, status: "failed", error: { code: "llm_unavailable", message: "Ollama is not reachable" } })));
    renderWithProviders(gate());
    expect(await screen.findByRole("alert")).toHaveTextContent("Ollama is not reachable");
  });
});

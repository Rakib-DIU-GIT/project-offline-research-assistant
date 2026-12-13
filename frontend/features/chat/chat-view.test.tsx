import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/server";
import { renderWithProviders } from "@/tests/utils";
import { makeCitation, makeDoc } from "@/tests/fixtures";
import { useChatStore } from "@/stores/chat-store";
import { useAnalysisStore } from "@/stores/analysis-store";
import { useDocumentsStore } from "@/stores/documents-store";
import { ChatView } from "./chat-view";

const BASE = "http://localhost:8000";
const status = {
  offline_mode: true,
  embedding: { model: "m", path: null, available: true, loaded: true, dimension: 384, device: "cpu", error: null },
  llm: { provider: "ollama", base_url: "http://localhost:11434", model: "llama3.2:3b", reachable: true, model_available: true, error: null },
  ocr: { enabled: false, available: false, engine: "tesseract", languages: "eng" },
  index: { vectors: 10, documents_ready: 1, documents_total: 1 },
  config: { chunk_size: 256, chunk_overlap: 48, top_k: 6, min_score: 0.35, max_upload_mb: 50, max_context_tokens: 3000 },
};

beforeEach(() => {
  useChatStore.setState({ messages: [] });
  useAnalysisStore.setState({ activeAnalysisId: null, lastByKind: {} });
  useDocumentsStore.setState({ selectedIds: [] });
  server.use(
    http.get(`${BASE}/api/documents`, () => HttpResponse.json([makeDoc()])),
    http.get(`${BASE}/api/system/status`, () => HttpResponse.json(status)),
  );
});

describe("ChatView", () => {
  it("disables the composer until at least one paper is ready", async () => {
    server.use(http.get(`${BASE}/api/documents`, () => HttpResponse.json([])));
    renderWithProviders(<ChatView />);
    expect(await screen.findByPlaceholderText(/Upload and process a paper/)).toBeDisabled();
  });

  it("sends the question with the selected paper scope and history, then tracks the run", async () => {
    let body: Record<string, unknown> = {};
    server.use(
      http.post(`${BASE}/api/research/chat`, async ({ request }) => {
        body = (await request.json()) as Record<string, unknown>;
        return HttpResponse.json({ analysis_id: "chat-1" }, { status: 202 });
      }),
    );
    useDocumentsStore.setState({ selectedIds: ["doc1"] });
    renderWithProviders(<ChatView />);
    const box = await screen.findByLabelText("Question");
    await waitFor(() => expect(box).toBeEnabled());
    await userEvent.type(box, "What datasets were used?{Enter}");

    await waitFor(() => expect(useAnalysisStore.getState().activeAnalysisId).toBe("chat-1"));
    expect(body).toMatchObject({ query: "What datasets were used?", document_ids: ["doc1"] });
    const [user, assistant] = useChatStore.getState().messages;
    expect(user.content).toBe("What datasets were used?");
    expect(assistant).toMatchObject({ status: "pending", analysisId: "chat-1" });
    expect(await screen.findByRole("button", { name: "Stop generating" })).toBeInTheDocument();
  });

  it("renders a finished answer with clickable citations, a sources list and the insufficient-evidence badge when applicable", async () => {
    useChatStore.setState({
      messages: [
        { id: "u", role: "user", content: "Q?", status: "done", createdAt: 1 },
        { id: "a", role: "assistant", content: "Gains of 2.1 BLEU [S1].", status: "done", citations: { S1: makeCitation({ page: 4 }) }, sufficientEvidence: true, createdAt: 2 },
        { id: "u2", role: "user", content: "Unrelated?", status: "done", createdAt: 3 },
        { id: "a2", role: "assistant", content: "The uploaded papers do not provide enough evidence to answer this.", status: "done", citations: {}, sufficientEvidence: false, createdAt: 4 },
      ],
    });
    renderWithProviders(<ChatView />);
    expect(await screen.findByRole("button", { name: /Open source S1.*page 4/ })).toBeInTheDocument();
    expect(screen.getByRole("list", { name: "Sources" })).toBeInTheDocument();
    expect(screen.getByText("Insufficient evidence in uploaded papers")).toBeInTheDocument();
  });

  it("shows a clear notice when the local LLM is not running", async () => {
    server.use(http.get(`${BASE}/api/system/status`, () => HttpResponse.json({ ...status, llm: { ...status.llm, reachable: false, model_available: false, error: "connection refused" } })));
    renderWithProviders(<ChatView />);
    expect(await screen.findByRole("status")).toHaveTextContent(/ollama serve/);
  });
});

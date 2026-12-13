import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/server";
import { renderWithProviders } from "@/tests/utils";
import { useUiStore } from "@/stores/ui-store";
import { useChatStore } from "@/stores/chat-store";
import { useDocumentsStore } from "@/stores/documents-store";
import { useAnalysisStore } from "@/stores/analysis-store";
import { useUploadStore } from "@/stores/upload-store";
import { ResetWorkspaceDialog } from "./reset-dialog";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push }), usePathname: () => "/" }));

const BASE = "http://localhost:8000";
const summary = { documents: 3, analyses: 5, evaluation_runs: 2, storage_bytes: 2_500_000, vectors: 120 };

beforeEach(() => {
  push.mockClear();
  useUiStore.setState({ resetDialogOpen: true });
  useChatStore.setState({ messages: [{ id: "u", role: "user", content: "hi", status: "done", createdAt: 1 }] });
  useDocumentsStore.setState({ selectedIds: ["a"] });
  useAnalysisStore.setState({ activeAnalysisId: "x", lastByKind: { chat: "x" } });
  useUploadStore.setState({ items: [{ id: "1", filename: "a.pdf", size: 1, phase: "accepted", progress: 1 }] });
  server.use(http.get(`${BASE}/api/workspace/summary`, () => HttpResponse.json(summary)));
});

describe("ResetWorkspaceDialog (start a new research)", () => {
  it("shows what will be removed with real counts; evaluation runs are unchecked by default", async () => {
    renderWithProviders(<ResetWorkspaceDialog />);
    expect(await screen.findByText(/3 papers · 2\.4 MB · 120 embeddings/)).toBeInTheDocument();
    expect(screen.getByText(/5 saved results/)).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: /Papers and their search index/ })).toBeChecked();
    expect(screen.getByRole("checkbox", { name: /Evaluation runs/ })).not.toBeChecked();
  });

  it("clears backend and browser state, then sends the user to the workspace", async () => {
    let body: unknown;
    server.use(
      http.post(`${BASE}/api/workspace/reset`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ documents_deleted: 3, analyses_deleted: 5, evaluation_runs_deleted: 0 });
      }),
      http.get(`${BASE}/api/documents`, () => HttpResponse.json([])),
      http.get(`${BASE}/api/system/status`, () => HttpResponse.error()),
    );
    renderWithProviders(<ResetWorkspaceDialog />);
    await screen.findByText(/3 papers/);
    await userEvent.click(screen.getByRole("button", { name: /Clear selected/ }));

    await waitFor(() => expect(push).toHaveBeenCalledWith("/workspace"));
    expect(body).toEqual({ documents: true, analyses: true, evaluation: false });
    expect(useChatStore.getState().messages).toEqual([]);
    expect(useDocumentsStore.getState().selectedIds).toEqual([]);
    expect(useAnalysisStore.getState()).toMatchObject({ activeAnalysisId: null, lastByKind: {} });
    expect(useUploadStore.getState().items).toEqual([]);
    expect(useUiStore.getState().resetDialogOpen).toBe(false);
  });

  it("can keep papers and clear only the history and chat", async () => {
    let body: unknown;
    server.use(
      http.post(`${BASE}/api/workspace/reset`, async ({ request }) => {
        body = await request.json();
        return HttpResponse.json({ documents_deleted: 0, analyses_deleted: 5, evaluation_runs_deleted: 0 });
      }),
      http.get(`${BASE}/api/documents`, () => HttpResponse.json([])),
      http.get(`${BASE}/api/system/status`, () => HttpResponse.error()),
    );
    renderWithProviders(<ResetWorkspaceDialog />);
    await screen.findByText(/3 papers/);
    await userEvent.click(screen.getByRole("checkbox", { name: /Papers and their search index/ }));
    await userEvent.click(screen.getByRole("button", { name: /Clear selected/ }));
    await waitFor(() => expect(push).toHaveBeenCalled());
    expect(body).toEqual({ documents: false, analyses: true, evaluation: false });
    expect(useDocumentsStore.getState().selectedIds).toEqual(["a"]); // papers kept, selection kept
    expect(useChatStore.getState().messages).toEqual([]);
  });

  it("disables the action when nothing is chosen and leaves state untouched on cancel", async () => {
    renderWithProviders(<ResetWorkspaceDialog />);
    await screen.findByText(/3 papers/);
    for (const name of [/Papers and their search index/, /Analysis history/, /Chat conversation/])
      await userEvent.click(screen.getByRole("checkbox", { name }));
    expect(screen.getByRole("button", { name: /Clear selected/ })).toBeDisabled();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(useChatStore.getState().messages).toHaveLength(1);
    expect(useUiStore.getState().resetDialogOpen).toBe(false);
  });

  it("keeps everything and shows an error when the backend refuses", async () => {
    server.use(http.post(`${BASE}/api/workspace/reset`, () => HttpResponse.json({ error: { code: "internal_error", message: "boom" } }, { status: 500 })));
    renderWithProviders(<ResetWorkspaceDialog />);
    await screen.findByText(/3 papers/);
    await userEvent.click(screen.getByRole("button", { name: /Clear selected/ }));
    await waitFor(() => expect(screen.getByRole("button", { name: /Clear selected/ })).toBeEnabled());
    expect(useChatStore.getState().messages).toHaveLength(1);
    expect(push).not.toHaveBeenCalled();
  });
});

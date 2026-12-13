import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/server";
import { renderWithProviders } from "@/tests/utils";
import { makeDoc } from "@/tests/fixtures";
import { useDocumentsStore } from "@/stores/documents-store";
import { SelectionBar } from "./selection-bar";
import { PapersMenu } from "./papers-menu";

const BASE = "http://localhost:8000";
let docs = [makeDoc({ id: "a", title: "Paper A" }), makeDoc({ id: "b", title: "Paper B" }), makeDoc({ id: "c", title: "Paper C" })];
let requested: string[] = [];

beforeEach(() => {
  docs = [makeDoc({ id: "a", title: "Paper A" }), makeDoc({ id: "b", title: "Paper B" }), makeDoc({ id: "c", title: "Paper C" })];
  requested = [];
  useDocumentsStore.setState({ selectedIds: [] });
  server.use(
    http.get(`${BASE}/api/documents`, () => HttpResponse.json(docs)),
    http.post(`${BASE}/api/documents/bulk-delete`, async ({ request }) => {
      const { document_ids } = (await request.json()) as { document_ids: string[] };
      requested = document_ids;
      docs = docs.filter((d) => !document_ids.includes(d.id));
      return HttpResponse.json({ deleted: document_ids, failed: [] });
    }),
    http.get(`${BASE}/api/system/status`, () => HttpResponse.error()),
    http.get(`${BASE}/api/workspace/summary`, () => HttpResponse.json({ documents: 0, analyses: 0, evaluation_runs: 0, storage_bytes: 0, vectors: 0 })),
    http.get(`${BASE}/api/analysis`, () => HttpResponse.json([])),
  );
});

describe("bulk delete", () => {
  it("selection bar is hidden without a selection and deletes only the selected papers in one request", async () => {
    const { container } = renderWithProviders(<SelectionBar />);
    await waitFor(() => expect(container).toBeEmptyDOMElement());
    useDocumentsStore.setState({ selectedIds: ["a", "c"] });
    expect(await screen.findByText("2 selected")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Delete selected" }));
    expect(await screen.findByText("Remove 2 papers?")).toBeInTheDocument();
    expect(screen.getByText("Paper A")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Remove 2" }));
    await waitFor(() => expect(requested).toEqual(["a", "c"]));
    await waitFor(() => expect(useDocumentsStore.getState().selectedIds).toEqual([]));
  });

  it("menu offers delete-all with the real paper count", async () => {
    renderWithProviders(<PapersMenu />);
    await userEvent.click(await screen.findByRole("button", { name: "Paper actions" }));
    await userEvent.click(await screen.findByRole("menuitem", { name: /Delete all papers \(3\)/ }));
    await userEvent.click(await screen.findByRole("button", { name: "Remove 3" }));
    await waitFor(() => expect(requested).toEqual(["a", "b", "c"]));
  });
});

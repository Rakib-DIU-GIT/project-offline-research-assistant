import { beforeEach, describe, expect, it } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/server";
import { renderWithProviders } from "@/tests/utils";
import { makeDoc } from "@/tests/fixtures";
import { useDocumentsStore } from "@/stores/documents-store";
import { DocumentList } from "./document-list";

const BASE = "http://localhost:8000";
const fresh = () => [
  makeDoc({ id: "a", title: "Paper A" }),
  makeDoc({ id: "b", title: "Paper B" }),
  makeDoc({ id: "c", title: "Broken Paper", status: "failed", error: { code: "encrypted_pdf", message: "PDF is password protected" } }),
  makeDoc({ id: "d", title: "Processing Paper", status: "processing" }),
];
let docs = fresh();

beforeEach(() => {
  docs = fresh();
  useDocumentsStore.setState({ selectedIds: [] });
  server.use(
    http.get(`${BASE}/api/documents`, () => HttpResponse.json(docs)),
    http.delete(`${BASE}/api/documents/:id`, ({ params }) => {
      docs = docs.filter((d) => d.id !== params.id);
      return new HttpResponse(null, { status: 204 });
    }),
  );
});

describe("DocumentList (API integration)", () => {
  it("lists documents with their status; only ready papers can be selected", async () => {
    renderWithProviders(<DocumentList />);
    expect(await screen.findByText("Paper A")).toBeInTheDocument();
    expect(screen.getByText("PDF is password protected")).toBeInTheDocument();
    expect(screen.getByRole("checkbox", { name: "Select Broken Paper" })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: "Select Processing Paper" })).toBeDisabled();
    expect(screen.getByRole("checkbox", { name: "Select Paper A" })).toBeEnabled();
  });

  it("selects papers and supports select-all over ready papers only", async () => {
    renderWithProviders(<DocumentList />);
    await userEvent.click(await screen.findByRole("checkbox", { name: "Select Paper A" }));
    expect(useDocumentsStore.getState().selectedIds).toEqual(["a"]);
    await userEvent.click(screen.getByRole("checkbox", { name: "Select all papers" }));
    expect(useDocumentsStore.getState().selectedIds.sort()).toEqual(["a", "b"]);
  });

  it("removes a paper after confirmation, refreshes the list and drops it from the selection", async () => {
    useDocumentsStore.setState({ selectedIds: ["a"] });
    renderWithProviders(<DocumentList />);
    await userEvent.click(await screen.findByRole("button", { name: "Remove Paper A" }));
    await userEvent.click(await screen.findByRole("button", { name: "Remove" }));
    await waitFor(() => expect(screen.queryByText("Paper A")).not.toBeInTheDocument());
    expect(useDocumentsStore.getState().selectedIds).toEqual([]);
  });

  it("prunes a stale selection when a selected paper is no longer ready", async () => {
    useDocumentsStore.setState({ selectedIds: ["a", "gone"] });
    renderWithProviders(<DocumentList />);
    await screen.findByText("Paper A");
    await waitFor(() => expect(useDocumentsStore.getState().selectedIds).toEqual(["a"]));
  });

  it("shows an actionable error when the backend is unreachable", async () => {
    server.use(http.get(`${BASE}/api/documents`, () => HttpResponse.error()));
    renderWithProviders(<DocumentList />);
    expect(await screen.findByRole("alert")).toHaveTextContent(/Backend not reachable/);
  });
});

import { beforeEach, describe, expect, it, vi } from "vitest";
import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { server } from "@/tests/server";
import { renderWithProviders } from "@/tests/utils";
import { makeDoc } from "@/tests/fixtures";
import { useUploadStore } from "@/stores/upload-store";
import { useAnalysisStore } from "@/stores/analysis-store";
import { UploadDropzone } from "./upload-dropzone";
import * as uploadService from "@/services/upload";

const BASE = "http://localhost:8000";

beforeEach(() => {
  useUploadStore.setState({ items: [] });
  useAnalysisStore.setState({ activeAnalysisId: null, lastByKind: {} });
  server.use(
    http.get(`${BASE}/api/system/status`, () => HttpResponse.json({ config: { max_upload_mb: 5 } })),
    http.get(`${BASE}/api/documents`, () => HttpResponse.json([])),
  );
});

const pdf = (name = "paper.pdf", size = 2048) => new File([new Uint8Array(size)], name, { type: "application/pdf" });

describe("UploadDropzone", () => {
  it("rejects non-PDF files client-side without calling the backend", async () => {
    const upload = vi.spyOn(uploadService, "uploadFiles");
    renderWithProviders(<UploadDropzone />);
    const input = screen.getByTestId("pdf-input");
    await userEvent.upload(input, new File(["hello"], "notes.txt", { type: "text/plain" }), { applyAccept: false });
    expect(await screen.findByText("Only PDF files are supported")).toBeInTheDocument();
    expect(upload).not.toHaveBeenCalled();
  });

  it("rejects files above the configured size limit", async () => {
    renderWithProviders(<UploadDropzone />);
    await waitFor(() => expect(screen.getByText(/up to 5 MB each/)).toBeInTheDocument());
    await userEvent.upload(screen.getByTestId("pdf-input"), pdf("huge.pdf", 6 * 1024 * 1024));
    expect(await screen.findByText("Larger than 5 MB")).toBeInTheDocument();
  });

  it("uploads multiple PDFs, reports per-file outcomes and attaches the pipeline to the first ingest job", async () => {
    const doc = makeDoc({ id: "d1", status: "queued", ingest_job_id: "job-d1" });
    vi.spyOn(uploadService, "uploadFiles").mockImplementation(async (files, onProgress) => {
      onProgress(0.5);
      onProgress(1);
      expect(files.map((f) => f.name)).toEqual(["a.pdf", "b.pdf"]);
      return {
        results: [
          { filename: "a.pdf", outcome: "accepted", document: doc, error: null },
          { filename: "b.pdf", outcome: "duplicate", document: makeDoc({ id: "d0" }), error: null },
        ],
      };
    });
    renderWithProviders(<UploadDropzone />);
    await userEvent.upload(screen.getByTestId("pdf-input"), [pdf("a.pdf"), pdf("b.pdf")]);

    expect(await screen.findByText("Uploaded — processing")).toBeInTheDocument();
    expect(screen.getByText("Already uploaded")).toBeInTheDocument();
    expect(useAnalysisStore.getState().activeAnalysisId).toBe("job-d1");
  });

  it("shows a failure when the backend is unreachable", async () => {
    vi.spyOn(uploadService, "uploadFiles").mockRejectedValue(new Error("Cannot reach the local backend."));
    renderWithProviders(<UploadDropzone />);
    await userEvent.upload(screen.getByTestId("pdf-input"), pdf());
    expect(await screen.findAllByText(/Cannot reach the local backend/)).not.toHaveLength(0);
  });
});

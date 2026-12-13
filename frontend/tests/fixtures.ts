import type { AnalysisEvent, Citation, PaperDocument, StageId } from "@/types/api";

export function makeDoc(over: Partial<PaperDocument> = {}): PaperDocument {
  return {
    id: "doc1",
    filename: "paper-a.pdf",
    title: "Attention Mechanisms for Low-Resource Translation",
    authors: ["A. Researcher", "B. Scholar"],
    year: 2023,
    abstract: "We study attention.",
    keywords: ["attention", "translation"],
    page_count: 9,
    num_chunks: 42,
    num_tokens: 9000,
    num_references: 18,
    size_bytes: 120_000,
    content_hash: "abc",
    status: "ready",
    error: null,
    used_ocr: false,
    uploaded_at: "2026-01-01T00:00:00Z",
    processed_at: "2026-01-01T00:00:10Z",
    ingest_job_id: "job1",
    processing_ms: 9500,
    ...over,
  };
}

export function makeCitation(over: Partial<Citation> = {}): Citation {
  return {
    id: 7,
    document_id: "doc1",
    document_title: "Attention Mechanisms for Low-Resource Translation",
    authors: ["A. Researcher"],
    year: 2023,
    page: 4,
    page_end: 4,
    section: "Results",
    snippet: "BLEU improved by 2.1 points.",
    score: 0.71,
    ...over,
  };
}

let seq = 0;
export function ev(
  type: AnalysisEvent["type"],
  stage?: StageId,
  data: Record<string, unknown> = {},
  extra: Partial<AnalysisEvent> = {},
): AnalysisEvent {
  seq += 1;
  return { seq, analysis_id: "a1", ts: "2026-01-01T00:00:00Z", type, stage, data, ...extra };
}
export const resetSeq = () => {
  seq = 0;
};

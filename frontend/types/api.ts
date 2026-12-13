/** Mirrors docs/API.md — keep in sync. */

export type StageId =
  | "ingestion"
  | "extraction"
  | "cleaning"
  | "tokenization"
  | "chunking"
  | "embedding"
  | "indexing"
  | "retrieval"
  | "context"
  | "generation"
  | "validation"
  | "completed";

export type StageStatus = "pending" | "running" | "completed" | "reused" | "skipped" | "failed";

export type AnalysisKind =
  | "ingest"
  | "chat"
  | "summary"
  | "literature_review"
  | "research_gaps"
  | "comparison"
  | "evaluation";

export type AnalysisStatus = "queued" | "running" | "completed" | "failed" | "cancelled";

export interface ApiErrorBody {
  code: string;
  message: string;
  details?: Record<string, unknown>;
}

export type DocumentStatus = "queued" | "processing" | "ready" | "failed";

export interface PaperDocument {
  id: string;
  filename: string;
  title: string;
  authors: string[];
  year: number | null;
  abstract: string | null;
  keywords: string[];
  page_count: number;
  num_chunks: number;
  num_tokens: number;
  num_references: number;
  size_bytes: number;
  content_hash: string;
  status: DocumentStatus;
  error: ApiErrorBody | null;
  used_ocr: boolean;
  uploaded_at: string;
  processed_at: string | null;
  ingest_job_id: string | null;
  processing_ms: number | null;
}

export interface PaperDocumentDetail extends PaperDocument {
  sections: { name: string; page_start: number; page_end: number; num_chunks: number }[];
  references: string[];
}

export interface UploadResultItem {
  filename: string;
  outcome: "accepted" | "duplicate" | "rejected";
  document: PaperDocument | null;
  error: ApiErrorBody | null;
}

export interface UploadResponse {
  results: UploadResultItem[];
}

export interface Citation {
  id: number;
  document_id: string;
  document_title: string;
  authors: string[];
  year: number | null;
  page: number;
  page_end: number;
  section: string;
  snippet: string;
  score: number;
}
export type CitationMap = Record<string, Citation>;

export interface CitationDetail {
  id: number;
  document_id: string;
  document_title: string;
  authors: string[];
  year: number | null;
  page: number;
  page_end: number;
  section: string;
  text: string;
  file_url: string;
}

export interface StageState {
  id: StageId;
  status: StageStatus;
  started_at: string | null;
  elapsed_ms: number | null;
  meta: Record<string, unknown>;
}

export interface Analysis<R = unknown> {
  id: string;
  kind: AnalysisKind;
  status: AnalysisStatus;
  document_ids: string[];
  query: string | null;
  options: Record<string, unknown>;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
  elapsed_ms: number | null;
  error: ApiErrorBody | null;
  stages: StageState[];
  result: R | null;
}

export type AnalysisEventType =
  | "analysis.started"
  | "stage.started"
  | "stage.progress"
  | "stage.completed"
  | "stage.reused"
  | "stage.skipped"
  | "stage.failed"
  | "token"
  | "analysis.completed"
  | "analysis.failed"
  | "analysis.cancelled";

export interface AnalysisEvent {
  seq: number;
  analysis_id: string;
  ts: string;
  type: AnalysisEventType;
  stage?: StageId;
  elapsed_ms?: number;
  data: Record<string, unknown>;
}

export interface SystemStatus {
  offline_mode: boolean;
  embedding: {
    model: string;
    path: string | null;
    available: boolean;
    loaded: boolean;
    dimension: number | null;
    device: string | null;
    error: string | null;
  };
  llm: {
    provider: "ollama";
    base_url: string;
    model: string;
    reachable: boolean;
    model_available: boolean;
    error: string | null;
  };
  ocr: { enabled: boolean; available: boolean; engine: string; languages: string };
  index: { vectors: number; documents_ready: number; documents_total: number };
  config: {
    chunk_size: number;
    chunk_overlap: number;
    top_k: number;
    min_score: number;
    max_upload_mb: number;
    max_context_tokens: number;
  };
}

/* ---------- Results ---------- */

export interface ValidationReport {
  citations_found: number;
  citations_valid: number;
  citations_removed: number;
  sentences_checked: number;
  unsupported_sentences: number;
  faithfulness: number | null;
}

export interface ChatResult {
  answer: string;
  sufficient_evidence: boolean;
  citations: CitationMap;
  retrieved: number;
  validation: ValidationReport;
}

export type SummarySectionKey =
  | "abstract_summary"
  | "objective"
  | "methodology"
  | "dataset"
  | "results"
  | "limitations"
  | "conclusion";

export interface SummaryResult {
  document_id: string;
  sections: Record<SummarySectionKey, { text: string; reported: boolean }>;
  citations: CitationMap;
  validation: ValidationReport;
}

export interface LiteratureReviewResult {
  title: string;
  sections: { key: string; heading: string; body: string }[];
  citations: CitationMap;
  documents: { id: string; title: string; authors: string[]; year: number | null }[];
  validation: ValidationReport;
}

export type GapCategory =
  | "author_stated_limitation"
  | "future_work"
  | "missing_evaluation"
  | "methodological_weakness"
  | "contradiction"
  | "other";

export interface ResearchGap {
  id: string;
  title: string;
  description: string;
  category: GapCategory;
  evidence_type: "evidence_supported" | "model_hypothesis";
  evidence: { quote: string; citation: string; verified: boolean }[];
  why_it_matters: string;
  future_direction: string;
  citations: string[];
}

export interface ResearchGapsResult {
  gaps: ResearchGap[];
  citations: CitationMap;
  validation: ValidationReport;
}

export type ComparisonField =
  | "objective"
  | "methodology"
  | "dataset"
  | "model_algorithm"
  | "evaluation_metrics"
  | "key_findings"
  | "limitations"
  | "contribution";

export interface ComparisonCell {
  value: string;
  reported: boolean;
  citations: string[];
}

export interface ComparisonResult {
  fields: ComparisonField[];
  rows: { document_id: string; title: string; cells: Record<string, ComparisonCell> }[];
  citations: CitationMap;
}

/* ---------- Evaluation ---------- */

export interface EvaluationDataset {
  name: string;
  questions: {
    id: string;
    question: string;
    relevant: { document: string; pages?: number[]; contains?: string[] }[];
    reference_answer?: string;
    expected_topics?: string[];
  }[];
}

export interface EvaluationMetrics {
  precision_at_k: Record<string, number>;
  recall_at_k: Record<string, number>;
  mrr: number | null;
  answer_faithfulness: number | null;
  citation_accuracy: number | null;
  source_coverage: number | null;
  mean_retrieval_ms: number | null;
  mean_generation_ms: number | null;
  topic_coverage: number | null;
}

export interface EvaluationRun {
  id: string;
  dataset_name: string;
  created_at: string;
  k_values: number[];
  run_generation: boolean;
  config: Record<string, unknown>;
  metrics: EvaluationMetrics;
  per_question: Record<string, unknown>[];
  warnings: string[];
}

export type EvaluationRunSummary = Pick<
  EvaluationRun,
  "id" | "dataset_name" | "created_at" | "k_values" | "run_generation" | "metrics"
>;

export interface ManualRating {
  id?: string;
  analysis_id: string;
  kind?: string;
  score: number;
  notes?: string | null;
  created_at?: string;
}

export interface EvaluationAggregate {
  literature_review: { n: number; mean: number } | null;
  research_gaps: { n: number; mean: number } | null;
  ingestion: { n: number; mean_ms: number } | null;
  query_latency: { n: number; mean_ms: number } | null;
}

/* ---------- Requests ---------- */

export interface ChatRequest {
  query: string;
  document_ids?: string[];
  top_k?: number;
  history?: { role: "user" | "assistant"; content: string }[];
}

export interface FocusRequest {
  document_ids: string[];
  focus?: string;
}

/* ---------- Workspace cleanup ---------- */

export interface WorkspaceSummary {
  documents: number;
  analyses: number;
  evaluation_runs: number;
  storage_bytes: number;
  vectors: number;
}

export interface BulkDeleteResponse {
  deleted: string[];
  failed: { id: string; error: ApiErrorBody }[];
}

export interface ResetRequest {
  documents?: boolean;
  analyses?: boolean;
  evaluation?: boolean;
}

export interface ResetResponse {
  documents_deleted: number;
  analyses_deleted: number;
  evaluation_runs_deleted: number;
}

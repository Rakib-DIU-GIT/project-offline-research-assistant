/** Backend base URL. Local only — the app makes no other network requests. */
export const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(/\/$/, "");

export const STAGE_ORDER = [
  "ingestion",
  "extraction",
  "cleaning",
  "tokenization",
  "chunking",
  "embedding",
  "indexing",
  "retrieval",
  "context",
  "generation",
  "validation",
  "completed",
] as const;

export const STAGE_LABELS: Record<(typeof STAGE_ORDER)[number], string> = {
  ingestion: "PDF Ingestion",
  extraction: "Text Extraction",
  cleaning: "Text Cleaning",
  tokenization: "Tokenization",
  chunking: "Chunking",
  embedding: "Embedding Generation",
  indexing: "Vector Indexing",
  retrieval: "Semantic Retrieval",
  context: "Context Construction",
  generation: "AI Response Generation",
  validation: "Citation Validation",
  completed: "Analysis Completed",
};

export const INGEST_STAGES = new Set(["ingestion", "extraction", "cleaning", "tokenization", "chunking", "embedding", "indexing", "completed"]);
export const QUERY_STAGES = new Set(["retrieval", "context", "generation", "validation", "completed"]);

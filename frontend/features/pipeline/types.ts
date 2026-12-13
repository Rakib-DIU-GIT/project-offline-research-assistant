/** Shapes of `data` on stage events (see docs/API.md → Stage metadata). All fields optional: the UI never assumes presence. */
export interface IngestionMeta { filename: string; size_bytes: number; pages: number; sha256_prefix: string }
export interface ExtractionMeta {
  pages: number; characters: number; words: number; used_ocr: boolean; ocr_pages: number;
  title: string; authors: string[]; year: number | null; keywords: string[];
  abstract_found: boolean; references_found: number; text_preview: string;
}
export interface CleaningMeta {
  chars_before: number; chars_after: number; headers_footers_removed: number; hyphenations_fixed: number;
  sample_before: string; sample_after: string;
}
export interface TokenizationMeta { tokenizer: string; total_tokens: number; sample_tokens: string[] }
export interface ChunkPreview { index: number; page: number; section: string; tokens: number; text: string }
export interface ChunkingMeta { num_chunks: number; chunk_size: number; chunk_overlap: number; avg_tokens: number; preview: ChunkPreview[] }
export interface EmbeddingMeta {
  model: string; dimension: number; num_vectors: number; device: string; vectors_per_sec: number; sample_vector: number[];
}
export interface IndexingMeta { index_type: string; added: number; total_vectors: number }
export interface ReusedMeta { documents: number; chunks: number; tokens: number; index_vectors: number; embedding_model: string }
export interface RetrievalHit {
  chunk_id: number; document_id: string; document_title: string; page: number; section: string;
  score: number; selected: boolean; snippet: string;
}
export interface RetrievalMeta {
  num_queries: number; top_k: number; threshold: number; num_candidates: number; num_selected: number;
  top_score: number | null; insufficient_evidence: boolean; results: RetrievalHit[];
}
export interface ContextSource { ref: string; chunk_id: number; document_id: string; document_title: string; page: number }
export interface ContextMeta { num_chunks: number; context_tokens: number; budget_tokens: number; truncated: boolean; sources: ContextSource[] }
export interface GenerationMeta { model: string; tokens: number; tokens_per_sec: number; steps: number; reason?: string }
export interface ValidationMeta {
  citations_found: number; citations_valid: number; citations_removed: number;
  sentences_checked: number; unsupported_sentences: number; faithfulness: number | null;
  evidence_quotes_verified?: number; evidence_quotes_rejected?: number;
}

import { formatBytes, formatDuration, formatNumber } from "@/lib/utils";
import type { StageId } from "@/types/api";
import type { StageView } from "@/lib/pipeline";
import type * as M from "./types";

/** One honest line describing a stage, derived only from its real event metadata. */
export function stageSummary(id: StageId, v: StageView): string {
  const m = v.meta as Record<string, never>;
  const get = <T,>(k: string) => m[k] as T | undefined;

  if (v.status === "reused") {
    const r = v.meta as Partial<M.ReusedMeta>;
    return r.documents != null ? `Done at upload · ${r.documents} papers · ${formatNumber(r.chunks)} chunks` : "Done at upload";
  }
  if (v.status === "skipped") return `Skipped${get<string>("reason") ? ` · ${String(get<string>("reason")).replaceAll("_", " ")}` : ""}`;
  if (v.status === "failed") return "Failed";

  if (v.status === "running") {
    const p = v.progress;
    if (p && p.total > 0) return `${p.label ? `${p.label} · ` : ""}${formatNumber(p.current)} / ${formatNumber(p.total)}`;
    if (id === "generation") return "Streaming from local model…";
    return "Working…";
  }
  if (v.status === "pending") return "";

  switch (id) {
    case "ingestion":
      return `${get<number>("pages") ?? "?"} page${get<number>("pages") === 1 ? "" : "s"} · ${formatBytes(get<number>("size_bytes") ?? 0)}`;
    case "extraction":
      return `${formatNumber(get<number>("words"))} words${get<boolean>("used_ocr") ? " · OCR" : ""}`;
    case "cleaning":
      return `${formatNumber(get<number>("chars_before"))} → ${formatNumber(get<number>("chars_after"))} chars`;
    case "tokenization":
      return `${formatNumber(get<number>("total_tokens"))} tokens`;
    case "chunking":
      return `${formatNumber(get<number>("num_chunks"))} chunks · avg ${formatNumber(get<number>("avg_tokens"))} tok`;
    case "embedding":
      return `${formatNumber(get<number>("num_vectors"))} × ${get<number>("dimension") ?? "?"}d · ${formatNumber(get<number>("vectors_per_sec"), 1)}/s`;
    case "indexing":
      return `+${formatNumber(get<number>("added"))} · ${formatNumber(get<number>("total_vectors"))} vectors total`;
    case "retrieval": {
      const r = v.meta as Partial<M.RetrievalMeta>;
      return r.insufficient_evidence
        ? "No chunk above threshold"
        : `${r.num_selected ?? 0}/${r.num_candidates ?? 0} selected${r.top_score != null ? ` · top ${r.top_score.toFixed(2)}` : ""}`;
    }
    case "context":
      return `${get<number>("num_chunks") ?? 0} chunks · ${formatNumber(get<number>("context_tokens"))}/${formatNumber(get<number>("budget_tokens"))} tok`;
    case "generation":
      return `${formatNumber(get<number>("tokens"))} tokens${get<number>("tokens_per_sec") ? ` · ${formatNumber(get<number>("tokens_per_sec"), 1)} tok/s` : ""}`;
    case "validation":
      return `${get<number>("citations_valid") ?? 0}/${get<number>("citations_found") ?? 0} citations valid`;
    case "completed":
      return `Finished in ${formatDuration((get<number>("elapsed_ms") ?? v.elapsedMs) as number | null)}`;
  }
}

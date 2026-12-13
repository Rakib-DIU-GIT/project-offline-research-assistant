import type { EvaluationDataset } from "@/types/api";

/** Light client-side validation so obvious mistakes are reported before a run starts. The backend validates again. */
export function parseDataset(text: string): { dataset?: EvaluationDataset; error?: string } {
  let json: unknown;
  try {
    json = JSON.parse(text);
  } catch {
    return { error: "File is not valid JSON." };
  }
  const d = json as Partial<EvaluationDataset>;
  if (!d || typeof d !== "object") return { error: "Dataset must be a JSON object." };
  if (typeof d.name !== "string" || !d.name.trim()) return { error: "Dataset needs a non-empty \"name\"." };
  if (!Array.isArray(d.questions) || d.questions.length === 0) return { error: "Dataset needs a non-empty \"questions\" array." };
  const ids = new Set<string>();
  for (const [i, q] of d.questions.entries()) {
    if (!q || typeof q.id !== "string" || typeof q.question !== "string" || !q.question.trim())
      return { error: `Question #${i + 1} needs string "id" and "question".` };
    if (ids.has(q.id)) return { error: `Duplicate question id "${q.id}".` };
    ids.add(q.id);
    if (!Array.isArray(q.relevant) || q.relevant.length === 0) return { error: `Question "${q.id}" needs at least one "relevant" entry.` };
    for (const r of q.relevant) {
      if (!r || typeof r.document !== "string" || !r.document.trim()) return { error: `Question "${q.id}": each relevant entry needs a "document".` };
    }
  }
  return { dataset: d as EvaluationDataset };
}

export function parseKValues(text: string): number[] | null {
  const ks = text
    .split(/[,\s]+/)
    .filter(Boolean)
    .map(Number);
  if (!ks.length || ks.some((k) => !Number.isInteger(k) || k < 1 || k > 50)) return null;
  return Array.from(new Set(ks)).sort((a, b) => a - b);
}

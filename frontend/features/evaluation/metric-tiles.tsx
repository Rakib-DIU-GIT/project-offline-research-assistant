import { Hint } from "@/components/ui/tooltip";
import { formatDuration, formatScore } from "@/lib/utils";
import type { EvaluationMetrics } from "@/types/api";

function Tile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  const body = (
    <div className="rounded-md border bg-card px-3 py-2">
      <p className="text-[11px] uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="text-lg font-semibold tabular">{value}</p>
    </div>
  );
  return hint ? <Hint label={hint}>{body}</Hint> : body;
}

const NA = "Not computed for this run (no generation run or no gold data).";

/** Only real, stored numbers are shown; null → "—". */
export function MetricTiles({ m }: { m: EvaluationMetrics }) {
  return (
    <div className="grid grid-cols-2 gap-2 sm:grid-cols-3 lg:grid-cols-4">
      <Tile label="MRR" value={formatScore(m.mrr)} />
      {Object.entries(m.precision_at_k).map(([k, v]) => (
        <Tile key={`p${k}`} label={`Precision@${k}`} value={formatScore(v)} />
      ))}
      {Object.entries(m.recall_at_k).map(([k, v]) => (
        <Tile key={`r${k}`} label={`Recall@${k}`} value={formatScore(v)} />
      ))}
      <Tile label="Faithfulness" value={formatScore(m.answer_faithfulness)} hint={m.answer_faithfulness == null ? NA : "Grounding proxy: share of answer sentences supported by their cited passages."} />
      <Tile label="Citation accuracy" value={formatScore(m.citation_accuracy)} hint={m.citation_accuracy == null ? NA : undefined} />
      <Tile label="Source coverage" value={formatScore(m.source_coverage)} hint={m.source_coverage == null ? NA : undefined} />
      <Tile label="Topic coverage" value={formatScore(m.topic_coverage)} hint={m.topic_coverage == null ? "Only computed when the dataset lists expected_topics." : undefined} />
      <Tile label="Retrieval time" value={formatDuration(m.mean_retrieval_ms)} hint="Mean per question" />
      <Tile label="Generation time" value={formatDuration(m.mean_generation_ms)} hint={m.mean_generation_ms == null ? NA : "Mean per question"} />
    </div>
  );
}

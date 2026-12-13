"use client";

import { useQuery } from "@/lib/use-query";
import { PageContainer, PageHeader, Section } from "@/components/shared/page";
import { qk } from "@/lib/query-keys";
import { formatDuration } from "@/lib/utils";
import { evaluationApi } from "@/services/evaluation";
import { ManualRatings } from "./manual-ratings";
import { RunForm } from "./run-form";
import { RunResults } from "./run-results";

function Observed() {
  const { data } = useQuery({ queryKey: qk.evalAggregate, queryFn: evaluationApi.aggregate });
  if (!data) return null;
  return (
    <Section title="Observed processing time (from your own runs)">
      <div className="grid grid-cols-2 gap-3 p-3.5 text-sm">
        <div>
          <p className="text-xs text-muted-foreground">Ingestion per paper</p>
          <p className="font-semibold tabular">{data.ingestion ? `${formatDuration(data.ingestion.mean_ms)} (n=${data.ingestion.n})` : "—"}</p>
        </div>
        <div>
          <p className="text-xs text-muted-foreground">Query analysis</p>
          <p className="font-semibold tabular">{data.query_latency ? `${formatDuration(data.query_latency.mean_ms)} (n=${data.query_latency.n})` : "—"}</p>
        </div>
      </div>
    </Section>
  );
}

export function EvaluationView() {
  return (
    <PageContainer className="max-w-4xl space-y-4">
      <PageHeader title="Evaluation" description="Measure retrieval and answer quality on a manually prepared test set. Only real, computed values are displayed." />
      <RunForm />
      <RunResults />
      <Observed />
      <ManualRatings />
    </PageContainer>
  );
}

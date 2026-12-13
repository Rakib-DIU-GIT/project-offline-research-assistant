"use client";

import { useMemo } from "react";
import { FileSearch, Loader2, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { CitedInline } from "@/components/shared/cited-markdown";
import { ErrorState } from "@/components/shared/error-state";
import { SourceList } from "@/components/shared/sources";
import { ValidationSummary } from "@/components/shared/validation-summary";
import { useAnalysis, useAnalysisHistory, useStartSummary } from "@/hooks/use-analysis";
import type { SummaryResult, SummarySectionKey } from "@/types/api";

const SECTIONS: [SummarySectionKey, string][] = [
  ["abstract_summary", "Abstract summary"],
  ["objective", "Research objective"],
  ["methodology", "Methodology"],
  ["dataset", "Dataset"],
  ["results", "Results"],
  ["limitations", "Limitations"],
  ["conclusion", "Conclusion"],
];

export function PaperSummary({ documentId, ready }: { documentId: string; ready: boolean }) {
  const start = useStartSummary();
  const { data: history } = useAnalysisHistory("summary", 50);
  const latest = useMemo(() => history?.find((a) => a.document_ids[0] === documentId), [history, documentId]);
  const { data: analysis } = useAnalysis<SummaryResult>(latest?.id);
  const running = start.isPending || latest?.status === "running" || latest?.status === "queued";
  const result = analysis?.status === "completed" ? analysis.result : null;

  return (
    <section className="rounded-lg border bg-card">
      <header className="flex items-center justify-between gap-2 border-b px-3.5 py-2.5">
        <h2 className="text-sm font-medium">Structured summary</h2>
        <Button size="sm" variant={result ? "outline" : "brand"} disabled={!ready || running} onClick={() => start.mutate(documentId)}>
          {running ? <Loader2 className="animate-spin" /> : <Sparkles />} {running ? "Summarizing…" : result ? "Regenerate" : "Summarize"}
        </Button>
      </header>
      <div className="p-3.5">
        {!latest && !running && (
          <p className="flex items-center gap-2 text-sm text-muted-foreground">
            <FileSearch className="size-4" /> Generate a concise, citation-backed summary from this paper only.
          </p>
        )}
        {running && !result && (
          <div className="space-y-2">
            <Skeleton className="h-3 w-3/4" />
            <Skeleton className="h-3 w-2/3" />
            <Skeleton className="h-3 w-1/2" />
          </div>
        )}
        {analysis?.status === "failed" && !running && <ErrorState error={analysis.error ?? new Error("Summary failed")} />}
        {result && (
          <div className="space-y-3">
            <dl className="space-y-3">
              {SECTIONS.map(([key, label]) => {
                const s = result.sections[key];
                return (
                  <div key={key}>
                    <dt className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{label}</dt>
                    <dd className="mt-0.5 text-sm leading-relaxed">
                      {s?.reported ? <CitedInline text={s.text} citations={result.citations} /> : <span className="italic text-muted-foreground">Not reported in the paper</span>}
                    </dd>
                  </div>
                );
              })}
            </dl>
            <div className="space-y-2 border-t pt-3">
              <ValidationSummary v={result.validation} />
              <SourceList citations={result.citations} />
            </div>
          </div>
        )}
      </div>
    </section>
  );
}

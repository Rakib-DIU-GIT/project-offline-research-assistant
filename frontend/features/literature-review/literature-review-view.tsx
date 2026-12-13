"use client";

import { useState } from "react";
import { BookOpenText, Copy, Download, Sparkles } from "lucide-react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { CitedMarkdown } from "@/components/shared/cited-markdown";
import { AnalysisGate } from "@/components/shared/analysis-gate";
import { HistoryMenu } from "@/components/shared/history-menu";
import { PageContainer, PageHeader } from "@/components/shared/page";
import { ScopeBar } from "@/components/shared/scope-bar";
import { SourceList } from "@/components/shared/sources";
import { ValidationSummary } from "@/components/shared/validation-summary";
import { useStartLiteratureReview } from "@/hooks/use-analysis";
import { useScope } from "@/hooks/use-scope";
import { downloadText, literatureReviewToMarkdown } from "@/lib/export";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { LiteratureReviewResult } from "@/types/api";

export function LiteratureReviewView() {
  const scope = useScope();
  const start = useStartLiteratureReview();
  const [focus, setFocus] = useState("");
  const running = start.isPending;
  const lastId = useAnalysisStore((s) => s.lastByKind.literature_review);

  const generate = () => start.mutate({ document_ids: scope.ids, focus: focus.trim() || undefined });

  return (
    <PageContainer className="max-w-3xl">
      <PageHeader
        title="Literature review"
        description="A structured review written only from your uploaded papers. Every claim cites its source."
        actions={<HistoryMenu kind="literature_review" />}
      />

      <div className="mb-5 space-y-2 rounded-lg border bg-card p-3">
        <ScopeBar min={2} />
        <div className="flex flex-col gap-2 sm:flex-row">
          <Input
            value={focus}
            onChange={(e) => setFocus(e.target.value)}
            placeholder="Optional focus, e.g. “transformer-based methods for low-resource languages”"
            maxLength={300}
            aria-label="Review focus"
          />
          <Button variant="brand" onClick={generate} disabled={running || scope.docs.length < 2}>
            <Sparkles /> {running ? "Starting…" : lastId ? "Regenerate" : "Generate review"}
          </Button>
        </div>
      </div>

      <AnalysisGate<LiteratureReviewResult>
        kind="literature_review"
        emptyIcon={BookOpenText}
        emptyTitle="No literature review yet"
        emptyDescription="Select two or more papers and generate a review. It is built from retrieved passages and citation-checked afterwards."
      >
        {(result) => (
          <article className="rounded-lg border bg-card p-5 sm:p-7">
            <div className="mb-4 flex flex-wrap items-start justify-between gap-2">
              <h2 className="text-lg font-semibold tracking-tight">{result.title}</h2>
              <div className="flex gap-1.5">
                <Button
                  size="xs"
                  variant="outline"
                  onClick={() => {
                    void navigator.clipboard?.writeText(literatureReviewToMarkdown(result));
                    toast.success("Copied as Markdown");
                  }}
                >
                  <Copy /> Copy
                </Button>
                <Button size="xs" variant="outline" onClick={() => downloadText("literature-review.md", literatureReviewToMarkdown(result))}>
                  <Download /> .md
                </Button>
              </div>
            </div>
            <div className="mb-5">
              <ValidationSummary v={result.validation} />
            </div>
            {result.sections.map((s) => (
              <section key={s.key} className="mb-5 last:mb-0">
                <h3 className="mb-1 border-b pb-1 text-sm font-semibold uppercase tracking-wide text-muted-foreground">{s.heading}</h3>
                <CitedMarkdown text={s.body} citations={result.citations} />
              </section>
            ))}
            <section className="mt-6 border-t pt-4">
              <h3 className="mb-2 text-sm font-semibold uppercase tracking-wide text-muted-foreground">Sources</h3>
              <SourceList citations={result.citations} />
            </section>
          </article>
        )}
      </AnalysisGate>
    </PageContainer>
  );
}

"use client";

import { useRouter } from "next/navigation";
import { BookOpenText, GitCompareArrows, MessageSquareText, Telescope } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ScopeBar } from "@/components/shared/scope-bar";
import { useStartComparison, useStartLiteratureReview, useStartResearchGaps } from "@/hooks/use-analysis";
import { useScope } from "@/hooks/use-scope";

/** Starts a real analysis over the selected papers, then jumps to the page that renders its result. */
export function AnalysisToolbar() {
  const router = useRouter();
  const scope = useScope();
  const review = useStartLiteratureReview();
  const gaps = useStartResearchGaps();
  const compare = useStartComparison();
  const n = scope.docs.length;
  const busy = review.isPending || gaps.isPending || compare.isPending;

  return (
    <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border bg-card p-3">
      <ScopeBar />
      <div className="flex flex-wrap items-center gap-1.5">
        <Button
          size="sm"
          variant="outline"
          disabled={busy || n < 2}
          onClick={() => review.mutate({ document_ids: scope.ids }, { onSuccess: () => router.push("/literature-review") })}
        >
          <BookOpenText /> Literature review
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={busy || n < 1}
          onClick={() => gaps.mutate({ document_ids: scope.ids }, { onSuccess: () => router.push("/research-gaps") })}
        >
          <Telescope /> Research gaps
        </Button>
        <Button
          size="sm"
          variant="outline"
          disabled={busy || n < 2 || n > 8}
          onClick={() => compare.mutate(scope.ids, { onSuccess: () => router.push("/comparison") })}
        >
          <GitCompareArrows /> Compare
        </Button>
        <Button size="sm" variant="brand" disabled={n < 1} onClick={() => router.push("/chat")}>
          <MessageSquareText /> Ask questions
        </Button>
      </div>
    </div>
  );
}

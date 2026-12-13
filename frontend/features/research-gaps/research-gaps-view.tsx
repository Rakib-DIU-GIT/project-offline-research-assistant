"use client";

import { useMemo, useState } from "react";
import { Sparkles, Telescope } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs";
import { AnalysisGate } from "@/components/shared/analysis-gate";
import { EmptyState } from "@/components/shared/empty-state";
import { HistoryMenu } from "@/components/shared/history-menu";
import { PageContainer, PageHeader } from "@/components/shared/page";
import { ScopeBar } from "@/components/shared/scope-bar";
import { ValidationSummary } from "@/components/shared/validation-summary";
import { useStartResearchGaps } from "@/hooks/use-analysis";
import { useScope } from "@/hooks/use-scope";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { ResearchGapsResult } from "@/types/api";
import { GapCard } from "./gap-card";

type Filter = "all" | "evidence_supported" | "model_hypothesis";

function Results({ result }: { result: ResearchGapsResult }) {
  const [filter, setFilter] = useState<Filter>("all");
  const counts = useMemo(
    () => ({
      all: result.gaps.length,
      evidence_supported: result.gaps.filter((g) => g.evidence_type === "evidence_supported").length,
      model_hypothesis: result.gaps.filter((g) => g.evidence_type === "model_hypothesis").length,
    }),
    [result.gaps],
  );
  const shown = filter === "all" ? result.gaps : result.gaps.filter((g) => g.evidence_type === filter);

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <Tabs value={filter} onValueChange={(v) => setFilter(v as Filter)}>
          <TabsList>
            <TabsTrigger value="all">All · {counts.all}</TabsTrigger>
            <TabsTrigger value="evidence_supported">Evidence-supported · {counts.evidence_supported}</TabsTrigger>
            <TabsTrigger value="model_hypothesis">Hypotheses · {counts.model_hypothesis}</TabsTrigger>
          </TabsList>
        </Tabs>
        <ValidationSummary v={result.validation} />
      </div>
      <p className="text-xs text-muted-foreground">
        A gap is marked <strong>evidence-supported</strong> only when a quote from the papers was found verbatim in the cited passage. Everything else is a model-generated hypothesis.
      </p>
      {shown.length === 0 ? (
        <EmptyState title="Nothing in this category" className="rounded-lg border border-dashed" />
      ) : (
        shown.map((g) => <GapCard key={g.id} gap={g} citations={result.citations} />)
      )}
    </div>
  );
}

export function ResearchGapsView() {
  const scope = useScope();
  const start = useStartResearchGaps();
  const [focus, setFocus] = useState("");
  const lastId = useAnalysisStore((s) => s.lastByKind.research_gaps);

  return (
    <PageContainer className="max-w-3xl">
      <PageHeader
        title="Research gaps"
        description="Limitations, missing evaluations and open questions found in your papers — evidence kept apart from hypotheses."
        actions={<HistoryMenu kind="research_gaps" />}
      />
      <div className="mb-5 space-y-2 rounded-lg border bg-card p-3">
        <ScopeBar />
        <div className="flex flex-col gap-2 sm:flex-row">
          <Input value={focus} onChange={(e) => setFocus(e.target.value)} placeholder="Optional focus area" maxLength={300} aria-label="Research focus" />
          <Button
            variant="brand"
            disabled={start.isPending || scope.docs.length < 1}
            onClick={() => start.mutate({ document_ids: scope.ids, focus: focus.trim() || undefined })}
          >
            <Sparkles /> {start.isPending ? "Starting…" : lastId ? "Re-analyse" : "Identify gaps"}
          </Button>
        </div>
      </div>
      <AnalysisGate<ResearchGapsResult>
        kind="research_gaps"
        emptyIcon={Telescope}
        emptyTitle="No gap analysis yet"
        emptyDescription="The analyzer searches for stated limitations, future work and missing evaluations, then verifies every quote against the source."
      >
        {(result) => <Results result={result} />}
      </AnalysisGate>
    </PageContainer>
  );
}

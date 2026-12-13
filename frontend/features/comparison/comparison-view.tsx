"use client";

import { Download, GitCompareArrows, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { AnalysisGate } from "@/components/shared/analysis-gate";
import { HistoryMenu } from "@/components/shared/history-menu";
import { PageContainer, PageHeader } from "@/components/shared/page";
import { ScopeBar } from "@/components/shared/scope-bar";
import { useStartComparison } from "@/hooks/use-analysis";
import { useScope } from "@/hooks/use-scope";
import { downloadText } from "@/lib/export";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { ComparisonResult } from "@/types/api";
import { ComparisonTable, FIELD_LABEL, NOT_REPORTED } from "./comparison-table";

function toCsv(r: ComparisonResult): string {
  const esc = (s: string) => `"${s.replaceAll('"', '""').replace(/\s*\[S\d+\]/g, "")}"`;
  const header = ["Paper", ...r.fields.map((f) => FIELD_LABEL[f])].map(esc).join(",");
  const rows = r.rows.map((row) =>
    [row.title, ...r.fields.map((f) => (row.cells[f]?.reported ? row.cells[f].value : NOT_REPORTED))].map(esc).join(","),
  );
  return [header, ...rows].join("\n");
}

export function ComparisonView() {
  const scope = useScope();
  const start = useStartComparison();
  const lastId = useAnalysisStore((s) => s.lastByKind.comparison);
  const tooMany = scope.docs.length > 8;
  const invalid = scope.docs.length < 2 || tooMany;

  return (
    <PageContainer className="max-w-6xl">
      <PageHeader
        title="Paper comparison"
        description="Fields are extracted from each paper and verified against its text. Missing information is stated, never guessed."
        actions={<HistoryMenu kind="comparison" />}
      />
      <div className="mb-5 flex flex-wrap items-center justify-between gap-2 rounded-lg border bg-card p-3">
        <div className="space-y-1">
          <ScopeBar min={2} />
          {tooMany && <p className="text-xs text-warning">Comparison supports up to 8 papers — narrow the selection in the sidebar.</p>}
        </div>
        <Button variant="brand" disabled={start.isPending || invalid} onClick={() => start.mutate(scope.ids)}>
          <Sparkles /> {start.isPending ? "Starting…" : lastId ? "Re-compare" : "Compare papers"}
        </Button>
      </div>
      <AnalysisGate<ComparisonResult>
        kind="comparison"
        emptyIcon={GitCompareArrows}
        emptyTitle="No comparison yet"
        emptyDescription="Choose two or more papers to build a matrix of objectives, methods, datasets, metrics, findings and limitations."
      >
        {(result) => (
          <div className="space-y-2">
            <div className="flex justify-end">
              <Button size="xs" variant="outline" onClick={() => downloadText("paper-comparison.csv", toCsv(result), "text/csv")}>
                <Download /> CSV
              </Button>
            </div>
            <ComparisonTable result={result} />
          </div>
        )}
      </AnalysisGate>
    </PageContainer>
  );
}

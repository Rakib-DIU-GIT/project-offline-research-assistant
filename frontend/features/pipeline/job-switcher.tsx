"use client";

import { useMemo } from "react";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { useAnalysisHistory } from "@/hooks/use-analysis";
import { useDocuments } from "@/hooks/use-documents";
import { truncate } from "@/lib/utils";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { Analysis } from "@/types/api";

export const KIND_LABEL: Record<Analysis["kind"], string> = {
  ingest: "Ingest",
  chat: "Chat",
  summary: "Summary",
  literature_review: "Lit. review",
  research_gaps: "Gaps",
  comparison: "Comparison",
  evaluation: "Evaluation",
};

export function analysisLabel(a: Analysis, titles: Map<string, string>): string {
  const first = a.document_ids[0] ? titles.get(a.document_ids[0]) : undefined;
  const subject =
    a.kind === "ingest" ? (first ?? "document") : a.kind === "chat" ? (a.query ?? "question") : a.kind === "evaluation" ? "test set" : `${a.document_ids.length} papers`;
  return `${KIND_LABEL[a.kind]} · ${truncate(subject, 34)}`;
}

export function JobSwitcher() {
  const { data } = useAnalysisHistory(undefined, 25);
  const { documents } = useDocuments();
  const activeId = useAnalysisStore((s) => s.activeAnalysisId);
  const setActive = useAnalysisStore((s) => s.setActive);
  const titles = useMemo(() => new Map(documents.map((d) => [d.id, d.title])), [documents]);

  if (!data?.length) return null;
  const known = data.some((a) => a.id === activeId);

  return (
    <Select value={known ? (activeId ?? undefined) : undefined} onValueChange={setActive}>
      <SelectTrigger className="h-7 text-xs" aria-label="Select pipeline run">
        <SelectValue placeholder="Select a run…" />
      </SelectTrigger>
      <SelectContent>
        {data.map((a) => (
          <SelectItem key={a.id} value={a.id} className="text-xs">
            {analysisLabel(a, titles)}
          </SelectItem>
        ))}
      </SelectContent>
    </Select>
  );
}

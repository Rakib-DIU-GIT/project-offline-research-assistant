"use client";

import { useMemo } from "react";
import { useRouter } from "next/navigation";
import { ArrowUpRight, Trash2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { EmptyState } from "@/components/shared/empty-state";
import { analysisLabel, KIND_LABEL } from "@/features/pipeline/job-switcher";
import { useAnalysisHistory, useDeleteAnalysis } from "@/hooks/use-analysis";
import { useDocuments } from "@/hooks/use-documents";
import { useNow } from "@/hooks/use-now";
import { formatDuration, formatRelativeTime } from "@/lib/utils";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { Analysis, AnalysisKind, AnalysisStatus } from "@/types/api";

const ROUTE: Partial<Record<AnalysisKind, string>> = {
  chat: "/chat",
  literature_review: "/literature-review",
  research_gaps: "/research-gaps",
  comparison: "/comparison",
  evaluation: "/evaluation",
};

const STATUS_VARIANT: Record<AnalysisStatus, "success" | "brand" | "destructive" | "secondary" | "warning"> = {
  completed: "success",
  running: "brand",
  failed: "destructive",
  queued: "secondary",
  cancelled: "warning",
};

export function AnalysisHistory({ limit = 12, compact = false }: { limit?: number; compact?: boolean }) {
  const { data, isLoading } = useAnalysisHistory(undefined, limit);
  const { documents } = useDocuments();
  const del = useDeleteAnalysis();
  const router = useRouter();
  const now = useNow();
  const titles = useMemo(() => new Map(documents.map((d) => [d.id, d.title])), [documents]);

  const open = (a: Analysis) => {
    const store = useAnalysisStore.getState();
    if (a.kind === "ingest") {
      store.setActive(a.id);
      return;
    }
    store.open(a.kind, a.id);
    if (a.kind === "summary" && a.document_ids[0]) router.push(`/papers/${a.document_ids[0]}`);
    else if (ROUTE[a.kind]) router.push(ROUTE[a.kind] as string);
  };

  if (isLoading) return null;
  if (!data?.length) return <EmptyState title="No analyses yet" description="Results you generate are kept here and can be reopened at any time." className={compact ? "py-6" : undefined} />;

  return (
    <ul className="divide-y">
      {data.map((a) => (
        <li key={a.id} className="group flex items-center gap-2 px-3.5 py-2">
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm">{analysisLabel(a, titles)}</p>
            <p className="text-xs text-muted-foreground">
              {formatRelativeTime(a.created_at, now)} · {formatDuration(a.elapsed_ms)}
            </p>
          </div>
          <Badge variant={STATUS_VARIANT[a.status]}>{a.status}</Badge>
          <Button size="icon-xs" variant="ghost" aria-label={`Open ${KIND_LABEL[a.kind]} result`} onClick={() => open(a)}>
            <ArrowUpRight />
          </Button>
          <Button size="icon-xs" variant="ghost" aria-label="Delete analysis" disabled={a.status === "running"} onClick={() => del.mutate(a.id)}>
            <Trash2 />
          </Button>
        </li>
      ))}
    </ul>
  );
}

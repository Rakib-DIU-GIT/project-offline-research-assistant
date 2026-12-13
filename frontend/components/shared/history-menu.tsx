"use client";

import { History } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuLabel, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { useAnalysisHistory } from "@/hooks/use-analysis";
import { formatDuration, formatRelativeTime } from "@/lib/utils";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { AnalysisKind } from "@/types/api";
import { useNow } from "@/hooks/use-now";

/** Previous results of one analysis kind — selecting one makes it the displayed result. */
export function HistoryMenu({ kind }: { kind: AnalysisKind }) {
  const { data } = useAnalysisHistory(kind, 15);
  const open = useAnalysisStore((s) => s.open);
  const now = useNow();
  const items = (data ?? []).filter((a) => a.status === "completed");
  return (
    <DropdownMenu>
      <DropdownMenuTrigger asChild>
        <Button size="sm" variant="outline" disabled={!items.length}>
          <History /> History
        </Button>
      </DropdownMenuTrigger>
      <DropdownMenuContent align="end" className="w-64">
        <DropdownMenuLabel>Previous results</DropdownMenuLabel>
        {items.map((a) => (
          <DropdownMenuItem key={a.id} onSelect={() => open(kind, a.id)} className="flex-col items-start gap-0">
            <span className="text-sm">{formatRelativeTime(a.finished_at ?? a.created_at, now)}</span>
            <span className="text-xs text-muted-foreground">
              {a.document_ids.length} paper{a.document_ids.length === 1 ? "" : "s"} · {formatDuration(a.elapsed_ms)}
            </span>
          </DropdownMenuItem>
        ))}
      </DropdownMenuContent>
    </DropdownMenu>
  );
}

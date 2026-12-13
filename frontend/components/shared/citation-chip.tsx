"use client";

import { Tooltip, TooltipContent, TooltipTrigger } from "@/components/ui/tooltip";
import { cn } from "@/lib/utils";
import { useUiStore } from "@/stores/ui-store";
import type { Citation } from "@/types/api";

export function CitationChip({ refId, citation, className }: { refId: string; citation: Citation; className?: string }) {
  const open = useUiStore((s) => s.openCitation);
  return (
    <Tooltip>
      <TooltipTrigger asChild>
        <button
          type="button"
          onClick={() => open(citation)}
          aria-label={`Open source ${refId}: ${citation.document_title}, page ${citation.page}`}
          className={cn(
            "mx-0.5 inline-flex h-[1.15rem] -translate-y-px items-center rounded border border-brand/30 bg-brand-soft px-1 align-baseline font-mono text-[10px] font-medium leading-none text-brand transition-colors hover:bg-brand hover:text-brand-foreground",
            className,
          )}
        >
          {refId}
        </button>
      </TooltipTrigger>
      <TooltipContent className="max-w-64">
        <p className="font-medium">{citation.document_title}</p>
        <p className="text-muted-foreground">
          p.{citation.page}
          {citation.page_end > citation.page ? `–${citation.page_end}` : ""} · {citation.section}
        </p>
      </TooltipContent>
    </Tooltip>
  );
}

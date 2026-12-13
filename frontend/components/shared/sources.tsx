"use client";

import { useMemo } from "react";
import { FileText } from "lucide-react";
import { useUiStore } from "@/stores/ui-store";
import type { CitationMap } from "@/types/api";

/** Papers actually cited in a result, grouped by document, with a chip per cited source. */
export function SourceList({ citations, onlyRefs }: { citations: CitationMap; onlyRefs?: string[] }) {
  const open = useUiStore((s) => s.openCitation);
  const groups = useMemo(() => {
    const map = new Map<string, { title: string; items: { ref: string; page: number }[] }>();
    for (const [ref, c] of Object.entries(citations)) {
      if (onlyRefs && !onlyRefs.includes(ref)) continue;
      const g = map.get(c.document_id) ?? { title: c.document_title, items: [] };
      g.items.push({ ref, page: c.page });
      map.set(c.document_id, g);
    }
    return [...map.entries()];
  }, [citations, onlyRefs]);

  if (!groups.length) return null;
  return (
    <ul className="space-y-1" aria-label="Sources">
      {groups.map(([id, g]) => (
        <li key={id} className="flex flex-wrap items-center gap-x-2 gap-y-1 text-xs">
          <FileText className="size-3 shrink-0 text-muted-foreground" />
          <span className="min-w-0 max-w-full truncate font-medium">{g.title}</span>
          {g.items.map((it) => (
            <button
              key={it.ref}
              onClick={() => open(citations[it.ref])}
              className="rounded border bg-background px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground transition-colors hover:border-brand hover:text-brand"
            >
              {it.ref} · p.{it.page}
            </button>
          ))}
        </li>
      ))}
    </ul>
  );
}

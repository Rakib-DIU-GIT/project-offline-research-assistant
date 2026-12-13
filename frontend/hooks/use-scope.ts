"use client";

import { useMemo } from "react";
import { useSelectedDocuments } from "./use-documents";
import type { PaperDocument } from "@/types/api";

/** Papers an analysis will run on: the sidebar selection, or every ready paper when nothing is selected. */
export function useScope() {
  const { ready, selected, isLoading } = useSelectedDocuments();
  return useMemo(() => {
    const isAll = selected.length === 0;
    const docs: PaperDocument[] = isAll ? ready : selected;
    return {
      docs,
      ids: docs.map((d) => d.id),
      isAll,
      isLoading,
      hasPapers: ready.length > 0,
      label: !ready.length ? "No ready papers" : isAll ? `All ${ready.length} ready paper${ready.length === 1 ? "" : "s"}` : `${selected.length} selected paper${selected.length === 1 ? "" : "s"}`,
    };
  }, [ready, selected, isLoading]);
}

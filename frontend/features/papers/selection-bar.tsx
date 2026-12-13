"use client";

import { useState } from "react";
import { Trash2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { useDocuments } from "@/hooks/use-documents";
import { useDocumentsStore } from "@/stores/documents-store";
import { RemovePapersDialog } from "./remove-papers-dialog";
import type { PaperDocument } from "@/types/api";

/** Appears when papers are ticked: one-click bulk delete or clear the selection. */
export function SelectionBar() {
  const { documents } = useDocuments();
  const selectedIds = useDocumentsStore((s) => s.selectedIds);
  const clear = useDocumentsStore((s) => s.clear);
  const [pending, setPending] = useState<PaperDocument[]>([]);
  const selected = documents.filter((d) => selectedIds.includes(d.id));
  if (!selected.length) return null;
  return (
    <>
      <div className="flex items-center justify-between gap-2 border-b bg-brand-soft/60 px-3.5 py-1.5 text-sm" role="region" aria-label="Selection actions">
        <span className="font-medium">{selected.length} selected</span>
        <span className="flex gap-1.5">
          <Button size="xs" variant="outline" onClick={clear}>
            <X /> Clear selection
          </Button>
          <Button size="xs" variant="destructive" onClick={() => setPending(selected)}>
            <Trash2 /> Delete selected
          </Button>
        </span>
      </div>
      <RemovePapersDialog docs={pending} onOpenChange={(o) => !o && setPending([])} />
    </>
  );
}

"use client";

import { useState } from "react";
import { CheckSquare, Eraser, MoreHorizontal, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { DropdownMenu, DropdownMenuContent, DropdownMenuItem, DropdownMenuSeparator, DropdownMenuTrigger } from "@/components/ui/dropdown-menu";
import { useDocuments } from "@/hooks/use-documents";
import { useDocumentsStore } from "@/stores/documents-store";
import { useUiStore } from "@/stores/ui-store";
import type { PaperDocument } from "@/types/api";
import { RemovePapersDialog } from "./remove-papers-dialog";

/** Bulk actions for the paper list: select all, delete selected, delete everything, start a new research. */
export function PapersMenu() {
  const { documents, ready } = useDocuments();
  const selectedIds = useDocumentsStore((s) => s.selectedIds);
  const setSelected = useDocumentsStore((s) => s.setSelected);
  const openReset = useUiStore((s) => s.setResetDialogOpen);
  const [pending, setPending] = useState<PaperDocument[]>([]);
  const selected = documents.filter((d) => selectedIds.includes(d.id));

  return (
    <>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <Button variant="ghost" size="icon-xs" aria-label="Paper actions">
            <MoreHorizontal />
          </Button>
        </DropdownMenuTrigger>
        <DropdownMenuContent align="end" className="w-56">
          <DropdownMenuItem disabled={!ready.length} onSelect={() => setSelected(ready.map((d) => d.id))}>
            <CheckSquare /> Select all ready papers
          </DropdownMenuItem>
          <DropdownMenuItem disabled={!selected.length} onSelect={() => setPending(selected)}>
            <Trash2 /> Delete selected{selected.length ? ` (${selected.length})` : ""}
          </DropdownMenuItem>
          <DropdownMenuItem disabled={!documents.length} onSelect={() => setPending(documents)}>
            <Trash2 /> Delete all papers{documents.length ? ` (${documents.length})` : ""}
          </DropdownMenuItem>
          <DropdownMenuSeparator />
          <DropdownMenuItem onSelect={() => openReset(true)}>
            <Eraser /> Start a new research…
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <RemovePapersDialog docs={pending} onOpenChange={(o) => !o && setPending([])} />
    </>
  );
}

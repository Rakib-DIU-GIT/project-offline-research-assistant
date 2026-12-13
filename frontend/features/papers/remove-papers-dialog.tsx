"use client";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useBulkDeleteDocuments } from "@/hooks/use-workspace";
import type { PaperDocument } from "@/types/api";

/** Confirm and delete several papers at once. `docs` empty = closed. */
export function RemovePapersDialog({ docs, onOpenChange }: { docs: PaperDocument[]; onOpenChange: (open: boolean) => void }) {
  const remove = useBulkDeleteDocuments();
  const n = docs.length;
  return (
    <Dialog open={n > 0} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>
            Remove {n} paper{n === 1 ? "" : "s"}?
          </DialogTitle>
          <DialogDescription>
            The PDF files, text chunks and embeddings of {n === 1 ? "this paper" : "these papers"} are deleted from local storage. Past analyses keep their text.
          </DialogDescription>
        </DialogHeader>
        <ul className="scrollbar-thin max-h-40 space-y-0.5 overflow-y-auto rounded-md border bg-muted/30 p-2 text-xs">
          {docs.map((d) => (
            <li key={d.id} className="truncate" title={d.title}>
              {d.title}
            </li>
          ))}
        </ul>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button variant="destructive" disabled={remove.isPending} onClick={() => remove.mutate(docs.map((d) => d.id), { onSuccess: () => onOpenChange(false) })}>
            {remove.isPending ? "Removing…" : `Remove ${n}`}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

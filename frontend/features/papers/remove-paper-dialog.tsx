"use client";

import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useDeleteDocument } from "@/hooks/use-documents";
import type { PaperDocument } from "@/types/api";

export function RemovePaperDialog({
  doc,
  onOpenChange,
  onRemoved,
}: {
  doc: PaperDocument | null;
  onOpenChange: (open: boolean) => void;
  onRemoved?: () => void;
}) {
  const remove = useDeleteDocument();
  return (
    <Dialog open={!!doc} onOpenChange={onOpenChange}>
      <DialogContent>
        <DialogHeader>
          <DialogTitle>Remove paper?</DialogTitle>
          <DialogDescription>
            “{doc?.title}” is deleted from local storage together with its chunks and embeddings. Past analyses that cited it keep their text.
          </DialogDescription>
        </DialogHeader>
        <DialogFooter>
          <Button variant="outline" onClick={() => onOpenChange(false)}>
            Cancel
          </Button>
          <Button
            variant="destructive"
            disabled={remove.isPending}
            onClick={() => doc && remove.mutate(doc.id, {
                onSuccess: () => {
                  onOpenChange(false);
                  onRemoved?.();
                },
              })}
          >
            {remove.isPending ? "Removing…" : "Remove"}
          </Button>
        </DialogFooter>
      </DialogContent>
    </Dialog>
  );
}

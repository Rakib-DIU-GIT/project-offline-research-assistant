"use client";

import { useState } from "react";
import { Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useClearHistory } from "@/hooks/use-workspace";
import { useWorkspaceSummary } from "@/hooks/use-workspace";

/** Clears every saved analysis (reviews, gaps, comparisons, summaries, answers); papers are kept. */
export function ClearHistoryButton() {
  const [open, setOpen] = useState(false);
  const { data } = useWorkspaceSummary();
  const clear = useClearHistory();
  const n = data?.analyses ?? 0;
  return (
    <>
      <Button size="xs" variant="ghost" disabled={n === 0} onClick={() => setOpen(true)}>
        <Trash2 /> Clear history
      </Button>
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogHeader>
            <DialogTitle>Clear analysis history?</DialogTitle>
            <DialogDescription>
              {n} saved result{n === 1 ? "" : "s"} will be deleted. Your papers and their search index stay, so you can run new analyses right away.
            </DialogDescription>
          </DialogHeader>
          <DialogFooter>
            <Button variant="outline" onClick={() => setOpen(false)}>
              Cancel
            </Button>
            <Button variant="destructive" disabled={clear.isPending} onClick={() => clear.mutate(undefined, { onSuccess: () => setOpen(false) })}>
              {clear.isPending ? "Clearing…" : "Clear history"}
            </Button>
          </DialogFooter>
        </DialogContent>
      </Dialog>
    </>
  );
}

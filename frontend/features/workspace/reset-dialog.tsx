"use client";

import { useState } from "react";
import { useRouter } from "next/navigation";
import { Eraser, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { useResetWorkspace, useWorkspaceSummary, type ResetChoice } from "@/hooks/use-workspace";
import { formatBytes } from "@/lib/utils";
import { useChatStore } from "@/stores/chat-store";
import { useUiStore } from "@/stores/ui-store";

const DEFAULT_CHOICE: ResetChoice = { documents: true, analyses: true, chat: true, evaluation: false };

function Option({
  id,
  checked,
  onChange,
  title,
  detail,
  empty,
}: {
  id: string;
  checked: boolean;
  onChange: (v: boolean) => void;
  title: string;
  detail: string;
  empty: boolean;
}) {
  return (
    <label htmlFor={id} className="flex cursor-pointer items-start gap-2.5 rounded-md border p-2.5 transition-colors hover:bg-accent/40">
      <Checkbox id={id} className="mt-0.5" checked={checked} onCheckedChange={(v) => onChange(v === true)} />
      <span className="min-w-0 flex-1">
        <span className="block text-sm font-medium">{title}</span>
        <span className="block text-xs text-muted-foreground">{empty ? "Nothing to clear" : detail}</span>
      </span>
    </label>
  );
}

/** Mounted only while the dialog is open, so the checkbox state starts fresh every time. */
function ResetForm({ onClose }: { onClose: () => void }) {
  const router = useRouter();
  const { data, isLoading } = useWorkspaceSummary();
  const chatCount = useChatStore((s) => s.messages.length);
  const reset = useResetWorkspace();
  const [choice, setChoice] = useState<ResetChoice>(DEFAULT_CHOICE);
  const set = (k: keyof ResetChoice) => (v: boolean) => setChoice((c) => ({ ...c, [k]: v }));
  const anything = choice.documents || choice.analyses || choice.chat || choice.evaluation;

  return (
    <>
      <DialogHeader>
        <DialogTitle>Start a new research</DialogTitle>
        <DialogDescription>
          Clear your current workspace in one step so you can begin a fresh topic. Downloaded AI models are never touched.
        </DialogDescription>
      </DialogHeader>

      <div className="space-y-2">
        <Option
          id="reset-documents"
          checked={choice.documents}
          onChange={set("documents")}
          title="Papers and their search index"
          detail={data ? `${data.documents} paper${data.documents === 1 ? "" : "s"} · ${formatBytes(data.storage_bytes)} · ${data.vectors} embeddings` : "Counting…"}
          empty={!!data && data.documents === 0}
        />
        <Option
          id="reset-analyses"
          checked={choice.analyses}
          onChange={set("analyses")}
          title="Analysis history"
          detail={data ? `${data.analyses} saved result${data.analyses === 1 ? "" : "s"} (reviews, gaps, comparisons, summaries, answers)` : "Counting…"}
          empty={!!data && data.analyses === 0}
        />
        <Option
          id="reset-chat"
          checked={choice.chat}
          onChange={set("chat")}
          title="Chat conversation"
          detail={`${chatCount} message${chatCount === 1 ? "" : "s"} stored in this browser`}
          empty={chatCount === 0}
        />
        <Option
          id="reset-evaluation"
          checked={choice.evaluation}
          onChange={set("evaluation")}
          title="Evaluation runs"
          detail={data ? `${data.evaluation_runs} run${data.evaluation_runs === 1 ? "" : "s"} — kept by default because they are your thesis measurements` : "Counting…"}
          empty={!!data && data.evaluation_runs === 0}
        />
      </div>
      <p className="text-xs text-muted-foreground">This cannot be undone.</p>

      <DialogFooter>
        <Button variant="outline" onClick={onClose} disabled={reset.isPending}>
          Cancel
        </Button>
        <Button
          variant="destructive"
          disabled={!anything || isLoading || reset.isPending}
          onClick={() =>
            reset.mutate(choice, {
              onSuccess: () => {
                onClose();
                router.push("/workspace");
              },
            })
          }
        >
          {reset.isPending ? <Loader2 className="animate-spin" /> : <Eraser />} {reset.isPending ? "Clearing…" : "Clear selected"}
        </Button>
      </DialogFooter>
    </>
  );
}

export function ResetWorkspaceDialog() {
  const open = useUiStore((s) => s.resetDialogOpen);
  const setOpen = useUiStore((s) => s.setResetDialogOpen);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogContent className="max-w-md">{open && <ResetForm onClose={() => setOpen(false)} />}</DialogContent>
    </Dialog>
  );
}

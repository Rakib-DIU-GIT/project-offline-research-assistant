"use client";

import { memo } from "react";
import { AlertCircle, Copy, Loader2, ShieldAlert } from "lucide-react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { CitedMarkdown, stripUnknownMarkers } from "@/components/shared/cited-markdown";
import { SourceList } from "@/components/shared/sources";
import { STAGE_LABELS } from "@/lib/config";
import { usePipelineStore } from "@/stores/pipeline-store";
import type { ChatMessage } from "@/stores/chat-store";
import type { StageId } from "@/types/api";

const PHASE_TEXT: Partial<Record<StageId, string>> = {
  retrieval: "Searching your papers…",
  context: "Building context…",
  generation: "Writing answer…",
  validation: "Validating citations…",
};

function PendingBody({ analysisId }: { analysisId?: string }) {
  const live = usePipelineStore((s) => (s.state.analysisId === analysisId ? s.state : null));
  const running = live ? (Object.entries(live.stages).find(([, v]) => v.status === "running")?.[0] as StageId | undefined) : undefined;
  if (live?.tokenText) {
    return (
      <>
        <CitedMarkdown text={live.tokenText} citations={{}} />
        <p className="mt-1 flex items-center gap-1.5 text-[11px] text-muted-foreground">
          <Loader2 className="size-3 animate-spin" /> {running === "validation" ? "Validating citations…" : "Generating — citations are checked at the end"}
        </p>
      </>
    );
  }
  return (
    <p className="flex items-center gap-2 text-sm text-muted-foreground">
      <Loader2 className="size-3.5 animate-spin" />
      {(running && PHASE_TEXT[running]) || (running ? `${STAGE_LABELS[running]}…` : "Starting…")}
    </p>
  );
}

export const MessageBubble = memo(function MessageBubble({ message }: { message: ChatMessage }) {
  if (message.role === "user") {
    return (
      <div className="flex justify-end">
        <div className="max-w-[85%] whitespace-pre-wrap break-words rounded-2xl rounded-br-md bg-primary px-3.5 py-2 text-sm text-primary-foreground">
          {message.content}
        </div>
      </div>
    );
  }

  const citations = message.citations ?? {};
  const hasSources = Object.keys(citations).length > 0;

  return (
    <div className="flex gap-2.5">
      <div className="min-w-0 max-w-full flex-1 rounded-2xl rounded-tl-md border bg-card px-3.5 py-2.5">
        {message.status === "pending" && <PendingBody analysisId={message.analysisId} />}
        {message.status === "error" && (
          <p className="flex items-start gap-2 text-sm text-destructive">
            <AlertCircle className="mt-0.5 size-4 shrink-0" /> {message.error}
          </p>
        )}
        {message.status === "cancelled" && <p className="text-sm text-muted-foreground">Stopped.</p>}
        {message.status === "done" && (
          <>
            {message.sufficientEvidence === false && (
              <Badge variant="warning" className="mb-1.5">
                <ShieldAlert /> Insufficient evidence in uploaded papers
              </Badge>
            )}
            <CitedMarkdown text={message.content} citations={citations} />
            {hasSources && (
              <div className="mt-2.5 border-t pt-2">
                <p className="mb-1 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">Sources</p>
                <SourceList citations={citations} />
              </div>
            )}
            <div className="mt-1.5 flex justify-end">
              <Button
                variant="ghost"
                size="xs"
                onClick={() => {
                  void navigator.clipboard?.writeText(stripUnknownMarkers(message.content, citations));
                  toast.success("Copied");
                }}
              >
                <Copy /> Copy
              </Button>
            </div>
          </>
        )}
      </div>
    </div>
  );
});

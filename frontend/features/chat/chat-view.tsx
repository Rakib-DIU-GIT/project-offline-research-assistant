"use client";

import { useEffect, useRef, useState } from "react";
import { ArrowUp, MessageSquareText, Square, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Textarea } from "@/components/ui/input";
import { EmptyState } from "@/components/shared/empty-state";
import { ScopeBar } from "@/components/shared/scope-bar";
import { useCancelAnalysis } from "@/hooks/use-analysis";
import { useScope } from "@/hooks/use-scope";
import { useSystemStatus } from "@/hooks/use-system-status";
import { useChatStore } from "@/stores/chat-store";
import { MessageBubble } from "./message-bubble";
import { useSendChat } from "./use-chat";
import { LlmNotice } from "@/components/shared/llm-notice";

const SUGGESTIONS = [
  "What are the main limitations of these papers?",
  "Which methodologies are commonly used?",
  "What datasets were used?",
  "How do these papers differ?",
  "What research gaps can be identified?",
];

export function ChatView() {
  const messages = useChatStore((s) => s.messages);
  const clear = useChatStore((s) => s.clear);
  const scope = useScope();
  const send = useSendChat();
  const cancel = useCancelAnalysis();
  const { data: status } = useSystemStatus();
  const [text, setText] = useState("");
  const bottomRef = useRef<HTMLDivElement>(null);

  const pending = messages.find((m) => m.status === "pending");
  const lastLen = messages[messages.length - 1]?.content.length;

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ block: "end", behavior: "smooth" });
  }, [messages.length, pending?.id, lastLen]);

  const submit = (q: string) => {
    const query = q.trim();
    if (!query || pending || !scope.hasPapers || send.isPending) return;
    setText("");
    send.mutate({ query, documentIds: scope.isAll ? undefined : scope.ids });
  };

  const disabled = !scope.hasPapers || !!pending || send.isPending;

  return (
    <div className="mx-auto flex h-full w-full max-w-3xl flex-col">
      <div className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-4 py-4 sm:px-6">
        {messages.length === 0 ? (
          <EmptyState
            icon={MessageSquareText}
            title="Ask your papers"
            description="Answers come only from the uploaded papers and every claim links to its source page."
            action={
              scope.hasPapers && (
                <div className="flex max-w-xl flex-wrap justify-center gap-1.5">
                  {SUGGESTIONS.map((s) => (
                    <button
                      key={s}
                      onClick={() => submit(s)}
                      disabled={disabled}
                      className="rounded-full border px-2.5 py-1 text-xs text-muted-foreground transition-colors hover:border-brand/50 hover:text-foreground disabled:opacity-50"
                    >
                      {s}
                    </button>
                  ))}
                </div>
              )
            }
            className="h-full"
          />
        ) : (
          <div className="space-y-4">
            {messages.map((m) => (
              <MessageBubble key={m.id} message={m} />
            ))}
            <div ref={bottomRef} />
          </div>
        )}
      </div>

      <div className="shrink-0 space-y-2 border-t bg-background px-4 pb-3 pt-2.5 sm:px-6">
        <LlmNotice status={status} />
        <div className="flex items-center justify-between gap-2">
          <ScopeBar />
          {messages.length > 0 && (
            <Button variant="ghost" size="xs" onClick={clear} disabled={!!pending}>
              <Trash2 /> New chat
            </Button>
          )}
        </div>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            submit(text);
          }}
          className="relative"
        >
          <Textarea
            value={text}
            onChange={(e) => setText(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                submit(text);
              }
            }}
            rows={2}
            maxLength={2000}
            placeholder={scope.hasPapers ? "Ask a question about your papers…" : "Upload and process a paper to start asking questions"}
            disabled={!scope.hasPapers}
            aria-label="Question"
            className="min-h-[3.25rem] pr-12"
          />
          {pending?.analysisId ? (
            <Button type="button" size="icon-sm" variant="outline" className="absolute bottom-2 right-2" aria-label="Stop generating" onClick={() => cancel.mutate(pending.analysisId as string)}>
              <Square className="size-3" />
            </Button>
          ) : (
            <Button type="submit" size="icon-sm" variant="brand" className="absolute bottom-2 right-2" aria-label="Send question" disabled={!text.trim() || disabled}>
              <ArrowUp />
            </Button>
          )}
        </form>
      </div>
    </div>
  );
}

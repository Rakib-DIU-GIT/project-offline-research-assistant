"use client";

import { memo } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { Check, ChevronRight, History, Minus, X } from "lucide-react";
import { cn, formatDuration } from "@/lib/utils";
import { STAGE_LABELS } from "@/lib/config";
import type { StageView } from "@/lib/pipeline";
import type { StageId, StageStatus } from "@/types/api";
import { hasDetails, StageDetails } from "./stage-details";
import { stageSummary } from "./summary";
import { useElapsed } from "./use-elapsed";

function Node({ status }: { status: StageStatus }) {
  const base = "relative z-10 flex size-5 shrink-0 items-center justify-center rounded-full border text-[10px] transition-colors";
  switch (status) {
    case "running":
      return (
        <span className={cn(base, "border-brand bg-brand-soft")}>
          <span className="absolute inset-0 animate-ping rounded-full bg-brand/30" />
          <span className="size-2 rounded-full bg-brand" />
        </span>
      );
    case "completed":
      return (
        <motion.span initial={{ scale: 0.6 }} animate={{ scale: 1 }} className={cn(base, "border-brand bg-brand text-brand-foreground")}>
          <Check className="size-3" strokeWidth={3} />
        </motion.span>
      );
    case "reused":
      return (
        <span className={cn(base, "border-success/60 bg-success-soft text-success")}>
          <History className="size-3" />
        </span>
      );
    case "skipped":
      return (
        <span className={cn(base, "border-dashed text-muted-foreground")}>
          <Minus className="size-3" />
        </span>
      );
    case "failed":
      return (
        <span className={cn(base, "border-destructive bg-destructive-soft text-destructive")}>
          <X className="size-3" strokeWidth={3} />
        </span>
      );
    default:
      return <span className={cn(base, "border-border bg-background")} />;
  }
}

function Connector({ status, nextStatus, last }: { status: StageStatus; nextStatus?: StageStatus; last: boolean }) {
  if (last) return null;
  const filled = status === "completed" || status === "reused" || status === "skipped";
  const flowing = filled && nextStatus === "running";
  return (
    <span aria-hidden className="absolute bottom-0 left-[9.5px] top-5 w-px bg-border">
      <motion.span
        className="absolute inset-x-0 top-0 origin-top bg-brand/70"
        initial={false}
        animate={{ scaleY: filled ? 1 : 0 }}
        transition={{ duration: 0.45, ease: "easeOut" }}
        style={{ height: "100%" }}
      />
      {flowing && (
        <span
          className="absolute inset-x-[-0.5px] top-0 h-full w-[2px] animate-[flow_0.8s_linear_infinite] opacity-80"
          style={{ backgroundImage: "linear-gradient(to bottom, var(--brand) 50%, transparent 50%)", backgroundSize: "2px 16px" }}
        />
      )}
    </span>
  );
}

interface Props {
  id: StageId;
  view: StageView;
  nextStatus?: StageStatus;
  last: boolean;
  applicable: boolean;
  open: boolean;
  tokenText: string;
  onToggle: (id: StageId) => void;
}

export const StageRow = memo(function StageRow({ id, view, nextStatus, last, applicable, open, tokenText, onToggle }: Props) {
  const elapsedLive = useElapsed(view.startedAt, view.status === "running");
  const expandable = hasDetails(id, view);
  const showOpen = expandable && open;
  const summary = applicable ? stageSummary(id, view) : "Runs when you query papers";
  const time = view.elapsedMs != null ? formatDuration(view.elapsedMs) : elapsedLive != null ? formatDuration(elapsedLive) : null;

  return (
    <li className={cn("relative pb-3", !applicable && "opacity-45")} data-stage={id} data-status={view.status}>
      <Connector status={view.status} nextStatus={nextStatus} last={last} />
      <button
        type="button"
        disabled={!expandable}
        onClick={() => onToggle(id)}
        aria-expanded={expandable ? showOpen : undefined}
        className={cn("flex w-full items-start gap-2.5 rounded-md text-left", expandable && "cursor-pointer")}
      >
        <Node status={view.status} />
        <span className="min-w-0 flex-1">
          <span className="flex items-center gap-1.5">
            <span className={cn("text-[13px] leading-5", view.status === "pending" ? "text-muted-foreground" : "font-medium")}>{STAGE_LABELS[id]}</span>
            {expandable && <ChevronRight className={cn("size-3 text-muted-foreground transition-transform", showOpen && "rotate-90")} />}
            {time && <span className="ml-auto font-mono text-[10px] text-muted-foreground tabular">{time}</span>}
          </span>
          {summary && <span className={cn("block truncate text-[11px] leading-4", view.status === "failed" ? "text-destructive" : "text-muted-foreground")}>{summary}</span>}
        </span>
      </button>

      <AnimatePresence initial={false}>
        {showOpen && (
          <motion.div
            key="details"
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={{ duration: 0.22, ease: "easeOut" }}
            className="overflow-hidden"
          >
            <div className="ml-[30px] pt-1.5">
              <StageDetails id={id} view={view} tokenText={tokenText} />
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </li>
  );
});

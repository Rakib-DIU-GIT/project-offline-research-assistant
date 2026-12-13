"use client";

import { useState } from "react";
import { CheckCircle2, ChevronDown, FlaskConical, Lightbulb, Quote, ShieldCheck, XCircle } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { CitedInline } from "@/components/shared/cited-markdown";
import { cn } from "@/lib/utils";
import type { CitationMap, GapCategory, ResearchGap } from "@/types/api";
import { useUiStore } from "@/stores/ui-store";

export const CATEGORY_LABEL: Record<GapCategory, string> = {
  author_stated_limitation: "Stated limitation",
  future_work: "Future work",
  missing_evaluation: "Missing evaluation",
  methodological_weakness: "Methodological weakness",
  contradiction: "Contradictory findings",
  other: "Other",
};

export function GapCard({ gap, citations }: { gap: ResearchGap; citations: CitationMap }) {
  const [open, setOpen] = useState(false);
  const openCitation = useUiStore((s) => s.openCitation);
  const supported = gap.evidence_type === "evidence_supported";

  return (
    <article className={cn("rounded-lg border bg-card", !supported && "border-dashed")} data-evidence={gap.evidence_type}>
      <header className="flex items-start gap-3 p-3.5">
        <div className="min-w-0 flex-1">
          <div className="mb-1 flex flex-wrap items-center gap-1.5">
            {supported ? (
              <Badge variant="success">
                <ShieldCheck /> Evidence-supported
              </Badge>
            ) : (
              <Badge variant="dashed">
                <FlaskConical /> Model hypothesis
              </Badge>
            )}
            <Badge variant="outline">{CATEGORY_LABEL[gap.category]}</Badge>
          </div>
          <h3 className="text-sm font-semibold leading-snug">{gap.title}</h3>
          <p className="mt-1 text-sm text-muted-foreground">
            <CitedInline text={gap.description} citations={citations} />
          </p>
        </div>
        <button onClick={() => setOpen((o) => !o)} aria-expanded={open} aria-label={open ? "Collapse details" : "Expand details"} className="rounded p-1 text-muted-foreground hover:bg-accent">
          <ChevronDown className={cn("size-4 transition-transform", open && "rotate-180")} />
        </button>
      </header>

      {open && (
        <div className="space-y-3 border-t px-3.5 py-3 text-sm">
          <div>
            <h4 className="mb-1 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">
              <Quote className="size-3" /> Supporting evidence
            </h4>
            {gap.evidence.length === 0 ? (
              <p className="text-muted-foreground">
                {supported ? "—" : "No verified quote from the papers supports this. Treat it as a suggestion to investigate, not a finding."}
              </p>
            ) : (
              <ul className="space-y-1.5">
                {gap.evidence.map((e, i) => (
                  <li key={i} className="rounded-md border-l-2 border-brand/50 bg-muted/40 py-1.5 pl-2.5 pr-2">
                    <p className="text-[13px] italic">“{e.quote}”</p>
                    <p className="mt-0.5 flex items-center gap-2 text-xs text-muted-foreground">
                      {citations[e.citation] ? (
                        <button className="font-mono text-brand hover:underline" onClick={() => openCitation(citations[e.citation])}>
                          {e.citation} · {citations[e.citation].document_title} p.{citations[e.citation].page}
                        </button>
                      ) : (
                        <span className="font-mono">{e.citation}</span>
                      )}
                      {e.verified ? (
                        <span className="inline-flex items-center gap-1 text-success">
                          <CheckCircle2 className="size-3" /> quote verified in source
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-warning">
                          <XCircle className="size-3" /> not found verbatim
                        </span>
                      )}
                    </p>
                  </li>
                ))}
              </ul>
            )}
          </div>
          <div className="grid gap-3 sm:grid-cols-2">
            <div>
              <h4 className="mb-1 text-xs font-medium uppercase tracking-wide text-muted-foreground">Why it matters</h4>
              <p className="text-muted-foreground">
                <CitedInline text={gap.why_it_matters} citations={citations} />
              </p>
            </div>
            <div>
              <h4 className="mb-1 flex items-center gap-1.5 text-xs font-medium uppercase tracking-wide text-muted-foreground">
                <Lightbulb className="size-3" /> Possible direction
              </h4>
              <p className="text-muted-foreground">
                <CitedInline text={gap.future_direction} citations={citations} />
              </p>
            </div>
          </div>
        </div>
      )}
    </article>
  );
}

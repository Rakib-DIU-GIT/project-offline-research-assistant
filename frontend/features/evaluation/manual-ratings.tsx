"use client";

import { useMemo } from "react";
import { Star } from "lucide-react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useQuery } from "@/lib/use-query";
import { toast } from "sonner";
import { Section } from "@/components/shared/page";
import { useAnalysisHistory } from "@/hooks/use-analysis";
import { useNow } from "@/hooks/use-now";
import { qk } from "@/lib/query-keys";
import { cn, formatRelativeTime } from "@/lib/utils";
import { evaluationApi } from "@/services/evaluation";
import { errorMessage } from "@/services/api";
import { KIND_LABEL } from "@/features/pipeline/job-switcher";

function Stars({ value, onRate, disabled }: { value: number | null; onRate: (n: number) => void; disabled?: boolean }) {
  return (
    <div className="flex" role="radiogroup" aria-label="Relevance rating">
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          type="button"
          role="radio"
          aria-checked={value === n}
          aria-label={`${n} of 5`}
          disabled={disabled}
          onClick={() => onRate(n)}
          className="p-0.5 text-muted-foreground/50 hover:text-warning disabled:opacity-50"
        >
          <Star className={cn("size-4", value != null && n <= value && "fill-warning text-warning")} />
        </button>
      ))}
    </div>
  );
}

/** Human relevance ratings for generated reviews / gap analyses — the only honest source for those two metrics. */
export function ManualRatings() {
  const qc = useQueryClient();
  const now = useNow();
  const { data: history } = useAnalysisHistory(undefined, 100);
  const ratings = useQuery({ queryKey: qk.ratings, queryFn: evaluationApi.ratings });
  const aggregate = useQuery({ queryKey: qk.evalAggregate, queryFn: evaluationApi.aggregate });
  const rate = useMutation({
    mutationFn: evaluationApi.rate,
    onSuccess: () => Promise.all([qc.invalidateQueries({ queryKey: qk.ratings }), qc.invalidateQueries({ queryKey: qk.evalAggregate })]),
    onError: (e) => toast.error("Could not save rating", { description: errorMessage(e) }),
  });

  const rated = useMemo(() => new Map((ratings.data ?? []).map((r) => [r.analysis_id, r.score])), [ratings.data]);
  const items = (history ?? []).filter((a) => a.status === "completed" && (a.kind === "literature_review" || a.kind === "research_gaps")).slice(0, 10);
  const agg = aggregate.data;

  return (
    <Section title="Manual relevance ratings">
      <div className="space-y-3 p-3.5">
        <p className="text-xs text-muted-foreground">
          Rate generated literature reviews and gap analyses from 1 (irrelevant) to 5 (fully relevant). Means below are computed only from your ratings.
        </p>
        <div className="flex flex-wrap gap-2 text-xs">
          {(["literature_review", "research_gaps"] as const).map((k) => (
            <span key={k} className="rounded-md border px-2 py-1">
              {KIND_LABEL[k]}: {agg?.[k] ? `${agg[k]!.mean.toFixed(2)} / 5 (n=${agg[k]!.n})` : "no ratings yet"}
            </span>
          ))}
        </div>
        {items.length === 0 ? (
          <p className="text-xs text-muted-foreground">Generate a literature review or research-gap analysis first.</p>
        ) : (
          <ul className="divide-y rounded-md border">
            {items.map((a) => (
              <li key={a.id} className="flex items-center justify-between gap-3 px-3 py-1.5 text-sm">
                <span className="min-w-0 truncate">
                  {KIND_LABEL[a.kind]} <span className="text-xs text-muted-foreground">· {formatRelativeTime(a.created_at, now)}</span>
                </span>
                <Stars value={rated.get(a.id) ?? null} disabled={rate.isPending} onRate={(score) => rate.mutate({ analysis_id: a.id, score })} />
              </li>
            ))}
          </ul>
        )}
      </div>
    </Section>
  );
}

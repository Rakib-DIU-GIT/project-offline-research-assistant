"use client";

import { useMemo, useState } from "react";
import { Download } from "lucide-react";
import { useQuery } from "@/lib/use-query";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button } from "@/components/ui/button";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { Section } from "@/components/shared/page";
import { qk } from "@/lib/query-keys";
import { evaluationApi } from "@/services/evaluation";
import { useAnalysisStore } from "@/stores/analysis-store";
import { MetricTiles } from "./metric-tiles";
import type { EvaluationRun } from "@/types/api";

function PerQuestion({ rows }: { rows: Record<string, unknown>[] }) {
  const cols = useMemo(() => {
    const keys: string[] = [];
    for (const r of rows) for (const [k, v] of Object.entries(r)) if ((v === null || typeof v !== "object") && !keys.includes(k)) keys.push(k);
    return keys.slice(0, 8);
  }, [rows]);
  if (!rows.length) return null;
  return (
    <div className="overflow-x-auto scrollbar-thin">
      <table className="w-full min-w-[32rem] text-xs">
        <thead>
          <tr className="border-b text-left text-muted-foreground">
            {cols.map((c) => (
              <th key={c} className="px-2 py-1.5 font-medium">
                {c.replaceAll("_", " ")}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i} className="border-b last:border-0">
              {cols.map((c) => (
                <td key={c} className="max-w-64 truncate px-2 py-1.5 tabular" title={String(r[c] ?? "")}>
                  {typeof r[c] === "number" ? Number(r[c]).toFixed(Number.isInteger(r[c]) ? 0 : 3) : r[c] == null ? "—" : String(r[c])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

function RunDetail({ run }: { run: EvaluationRun }) {
  const chart = run.k_values.map((k) => ({
    k: `K=${k}`,
    Precision: run.metrics.precision_at_k[String(k)] ?? 0,
    Recall: run.metrics.recall_at_k[String(k)] ?? 0,
  }));
  return (
    <div className="space-y-4 p-3.5">
      <div className="flex flex-wrap items-center justify-between gap-2 text-xs text-muted-foreground">
        <span>
          {run.dataset_name} · {run.per_question.length} questions · {run.run_generation ? "retrieval + generation" : "retrieval only"}
        </span>
        <span className="flex gap-1.5">
          <Button size="xs" variant="outline" asChild>
            <a href={evaluationApi.exportUrl(run.id, "csv")} download>
              <Download /> CSV
            </a>
          </Button>
          <Button size="xs" variant="outline" asChild>
            <a href={evaluationApi.exportUrl(run.id, "json")} download>
              <Download /> JSON
            </a>
          </Button>
        </span>
      </div>
      {run.warnings.length > 0 && (
        <ul className="space-y-1 rounded-md border border-warning/40 bg-warning-soft p-2.5 text-xs text-muted-foreground">
          {run.warnings.map((w, i) => (
            <li key={i}>{w}</li>
          ))}
        </ul>
      )}
      <MetricTiles m={run.metrics} />
      <div className="h-48 rounded-md border p-2">
        <ResponsiveContainer width="100%" height="100%">
          <BarChart data={chart} margin={{ left: -16, right: 8, top: 8 }}>
            <CartesianGrid vertical={false} stroke="var(--border)" />
            <XAxis dataKey="k" tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
            <YAxis domain={[0, 1]} tick={{ fontSize: 11, fill: "var(--muted-foreground)" }} axisLine={false} tickLine={false} />
            <Tooltip contentStyle={{ background: "var(--popover)", border: "1px solid var(--border)", borderRadius: 8, fontSize: 12 }} cursor={{ fill: "var(--accent)" }} />
            <Legend wrapperStyle={{ fontSize: 11 }} />
            <Bar dataKey="Precision" fill="var(--chart-1)" radius={[3, 3, 0, 0]} maxBarSize={28} />
            <Bar dataKey="Recall" fill="var(--chart-3)" radius={[3, 3, 0, 0]} maxBarSize={28} />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <details className="rounded-md border">
        <summary className="cursor-pointer px-3 py-2 text-sm font-medium">Per-question results</summary>
        <div className="border-t p-2">
          <PerQuestion rows={run.per_question} />
        </div>
      </details>
    </div>
  );
}

export function RunResults() {
  const runs = useQuery({ queryKey: qk.evalRuns, queryFn: evaluationApi.results });
  const activeEval = useAnalysisStore((s) => s.lastByKind.evaluation);
  // A manual pick only applies until a newer evaluation run is started.
  const [pick, setPick] = useState<{ id: string; epoch: string | undefined } | null>(null);
  const picked = pick && pick.epoch === activeEval ? pick.id : null;
  const selected = picked ?? runs.data?.[0]?.id ?? null;
  const detail = useQuery({ queryKey: qk.evalRun(selected), queryFn: () => evaluationApi.result(selected as string), enabled: !!selected });

  return (
    <Section
      title="Results"
      action={
        runs.data?.length ? (
          <Select value={selected ?? undefined} onValueChange={(id) => setPick({ id, epoch: activeEval })}>
            <SelectTrigger className="h-7 w-56 text-xs" aria-label="Select evaluation run">
              <SelectValue />
            </SelectTrigger>
            <SelectContent>
              {runs.data.map((r) => (
                <SelectItem key={r.id} value={r.id} className="text-xs">
                  {r.dataset_name} · {new Date(r.created_at).toLocaleString()}
                </SelectItem>
              ))}
            </SelectContent>
          </Select>
        ) : undefined
      }
    >
      {runs.isLoading && <Skeleton className="m-3.5 h-32" />}
      {runs.error && <ErrorState className="m-3.5" error={runs.error} />}
      {runs.data && !runs.data.length && (
        <EmptyState title="No evaluation runs yet" description="Run a dataset above. Nothing is shown here until real metrics have been computed." />
      )}
      {detail.isLoading && selected && <Skeleton className="m-3.5 h-32" />}
      {detail.data && <RunDetail run={detail.data} />}
    </Section>
  );
}

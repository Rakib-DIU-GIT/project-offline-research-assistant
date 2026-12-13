"use client";

import { CitedInline } from "@/components/shared/cited-markdown";
import { cn } from "@/lib/utils";
import type { ComparisonCell, ComparisonField, ComparisonResult } from "@/types/api";

export const FIELD_LABEL: Record<ComparisonField, string> = {
  objective: "Research objective",
  methodology: "Methodology",
  dataset: "Dataset",
  model_algorithm: "Model / algorithm",
  evaluation_metrics: "Evaluation metrics",
  key_findings: "Key findings",
  limitations: "Limitations",
  contribution: "Contribution",
};

export const NOT_REPORTED = "Not reported in the paper";

function Cell({ cell, citations }: { cell: ComparisonCell | undefined; citations: ComparisonResult["citations"] }) {
  if (!cell || !cell.reported) return <span className="italic text-muted-foreground/80">{NOT_REPORTED}</span>;
  return (
    <span>
      <CitedInline text={cell.value} citations={citations} />
      {cell.citations.map((ref) => (cell.value.includes(`[${ref}]`) ? null : <CitedInline key={ref} text={`[${ref}]`} citations={citations} />))}
    </span>
  );
}

export function ComparisonTable({ result }: { result: ComparisonResult }) {
  return (
    <>
      {/* Desktop / tablet: matrix with sticky paper column, scrolls inside its own container */}
      <div className="hidden overflow-x-auto rounded-lg border bg-card md:block scrollbar-thin" data-testid="comparison-matrix">
        <table className="w-max min-w-full border-collapse text-sm">
          <thead>
            <tr className="bg-muted/50 text-left text-xs uppercase tracking-wide text-muted-foreground">
              <th className="sticky left-0 z-10 w-56 min-w-56 bg-muted px-3 py-2 font-medium">Paper</th>
              {result.fields.map((f) => (
                <th key={f} className="px-3 py-2 font-medium">
                  <div className="w-72">{FIELD_LABEL[f]}</div>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {result.rows.map((row) => (
              <tr key={row.document_id} className="border-t align-top">
                <th scope="row" className="sticky left-0 z-10 bg-card px-3 py-2.5 text-left text-[13px] font-medium leading-snug">
                  {row.title}
                </th>
                {result.fields.map((f) => (
                  <td key={f} className={cn("px-3 py-2.5 leading-relaxed", !row.cells[f]?.reported && "bg-muted/20")}>
                    <div className="w-72 whitespace-normal break-words">
                      <Cell cell={row.cells[f]} citations={result.citations} />
                    </div>
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Mobile: one card per paper */}
      <div className="space-y-3 md:hidden">
        {result.rows.map((row) => (
          <article key={row.document_id} className="rounded-lg border bg-card p-3">
            <h3 className="mb-2 text-sm font-semibold leading-snug">{row.title}</h3>
            <dl className="space-y-2">
              {result.fields.map((f) => (
                <div key={f}>
                  <dt className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">{FIELD_LABEL[f]}</dt>
                  <dd className="text-sm">
                    <Cell cell={row.cells[f]} citations={result.citations} />
                  </dd>
                </div>
              ))}
            </dl>
          </article>
        ))}
      </div>
    </>
  );
}

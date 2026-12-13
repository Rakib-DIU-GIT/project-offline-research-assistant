"use client";

import { useState } from "react";
import Link from "next/link";
import { FileText, RotateCw, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Checkbox } from "@/components/ui/checkbox";
import { Skeleton } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/shared/empty-state";
import { ErrorState } from "@/components/shared/error-state";
import { useDocuments, useReprocessDocument } from "@/hooks/use-documents";
import { authorsLabel, formatBytes, formatNumber } from "@/lib/utils";
import { useDocumentsStore } from "@/stores/documents-store";
import type { PaperDocument } from "@/types/api";
import { DocumentStatusBadge } from "./document-status";
import { RemovePaperDialog } from "./remove-paper-dialog";
import { SelectionBar } from "./selection-bar";

export function PapersTable() {
  const { documents, ready, isLoading, error, refetch } = useDocuments();
  const selectedIds = useDocumentsStore((s) => s.selectedIds);
  const toggle = useDocumentsStore((s) => s.toggle);
  const setSelected = useDocumentsStore((s) => s.setSelected);
  const reprocess = useReprocessDocument();
  const [removing, setRemoving] = useState<PaperDocument | null>(null);

  if (isLoading) return <Skeleton className="h-40" />;
  if (error) return <ErrorState error={error} onRetry={() => refetch()} />;
  if (!documents.length)
    return <EmptyState icon={FileText} title="No papers yet" description="Upload research paper PDFs above. Text extraction, chunking and embedding all run locally." />;

  const all = ready.length > 0 && selectedIds.length === ready.length;

  return (
    <>
      <SelectionBar />
      <div className="overflow-x-auto scrollbar-thin">
        <table className="w-full min-w-[40rem] text-sm">
          <thead>
            <tr className="border-b text-left text-[11px] uppercase tracking-wide text-muted-foreground">
              <th className="w-8 py-2 pl-3.5">
                <Checkbox checked={all ? true : selectedIds.length ? "indeterminate" : false} onCheckedChange={() => setSelected(all ? [] : ready.map((d) => d.id))} aria-label="Select all ready papers" />
              </th>
              <th className="px-2 py-2 font-medium">Paper</th>
              <th className="px-2 py-2 font-medium">Status</th>
              <th className="px-2 py-2 text-right font-medium">Pages</th>
              <th className="px-2 py-2 text-right font-medium">Chunks</th>
              <th className="px-2 py-2 text-right font-medium">Size</th>
              <th className="w-20 py-2 pr-3.5" />
            </tr>
          </thead>
          <tbody>
            {documents.map((d) => (
              <tr key={d.id} className="border-b last:border-0 hover:bg-accent/40">
                <td className="py-2 pl-3.5 align-top">
                  <Checkbox checked={selectedIds.includes(d.id)} disabled={d.status !== "ready"} onCheckedChange={() => toggle(d.id)} aria-label={`Select ${d.title}`} />
                </td>
                <td className="max-w-0 px-2 py-2">
                  <Link href={`/papers/${d.id}`} className="block truncate font-medium hover:underline" title={d.title}>
                    {d.title}
                  </Link>
                  <p className="truncate text-xs text-muted-foreground">
                    {authorsLabel(d.authors)}
                    {d.year ? ` · ${d.year}` : ""}
                  </p>
                  {d.status === "failed" && <p className="truncate text-xs text-destructive">{d.error?.message}</p>}
                </td>
                <td className="px-2 py-2">
                  <DocumentStatusBadge status={d.status} />
                </td>
                <td className="px-2 py-2 text-right tabular">{d.status === "ready" ? d.page_count : "—"}</td>
                <td className="px-2 py-2 text-right tabular">{d.status === "ready" ? formatNumber(d.num_chunks) : "—"}</td>
                <td className="px-2 py-2 text-right text-muted-foreground tabular">{formatBytes(d.size_bytes)}</td>
                <td className="py-2 pr-3.5">
                  <div className="flex justify-end">
                    <Button variant="ghost" size="icon-xs" aria-label={`Reprocess ${d.title}`} onClick={() => reprocess.mutate(d.id)} disabled={d.status === "processing" || d.status === "queued"}>
                      <RotateCw />
                    </Button>
                    <Button variant="ghost" size="icon-xs" aria-label={`Remove ${d.title}`} onClick={() => setRemoving(d)}>
                      <Trash2 />
                    </Button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <RemovePaperDialog doc={removing} onOpenChange={(o) => !o && setRemoving(null)} />
    </>
  );
}

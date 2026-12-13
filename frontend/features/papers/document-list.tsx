"use client";

import { memo, useState } from "react";
import Link from "next/link";
import { RotateCw, Trash2 } from "lucide-react";
import { Checkbox } from "@/components/ui/checkbox";
import { Button } from "@/components/ui/button";
import { Hint } from "@/components/ui/tooltip";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/shared/error-state";
import { useDocuments, useReprocessDocument } from "@/hooks/use-documents";
import { useDocumentsStore } from "@/stores/documents-store";
import { cn } from "@/lib/utils";
import type { PaperDocument } from "@/types/api";
import { DocumentStatusIcon } from "./document-status";
import { RemovePaperDialog } from "./remove-paper-dialog";

const DocumentRow = memo(function DocumentRow({
  doc,
  selected,
  onRemove,
}: {
  doc: PaperDocument;
  selected: boolean;
  onRemove: (doc: PaperDocument) => void;
}) {
  const toggle = useDocumentsStore((s) => s.toggle);
  const reprocess = useReprocessDocument();
  const selectable = doc.status === "ready";

  return (
    <li
      className={cn(
        "group flex items-start gap-2 rounded-md px-2 py-1.5 transition-colors hover:bg-accent/60",
        selected && "bg-brand-soft/70 hover:bg-brand-soft",
      )}
    >
      <Checkbox
        className="mt-0.5"
        checked={selected}
        disabled={!selectable}
        onCheckedChange={() => toggle(doc.id)}
        aria-label={`Select ${doc.title}`}
      />
      <div className="min-w-0 flex-1">
        <Link href={`/papers/${doc.id}`} className="block truncate text-[13px] font-medium leading-snug hover:underline" title={doc.title}>
          {doc.title}
        </Link>
        <p className="flex items-center gap-1.5 truncate text-xs text-muted-foreground">
          <DocumentStatusIcon status={doc.status} className={cn("size-3 shrink-0", doc.status === "processing" && "animate-spin text-brand", doc.status === "ready" && "text-success", doc.status === "failed" && "text-destructive")} />
          {doc.status === "failed" ? (
            <span className="truncate text-destructive" title={doc.error?.message}>
              {doc.error?.message ?? "Processing failed"}
            </span>
          ) : doc.status === "ready" ? (
            <span className="truncate">
              {[doc.year, `${doc.page_count} pp`, `${doc.num_chunks} chunks`].filter(Boolean).join(" · ")}
            </span>
          ) : (
            <span>{doc.status === "queued" ? "Queued" : "Processing…"}</span>
          )}
        </p>
      </div>
      <div className="flex shrink-0 items-center opacity-100 transition-opacity md:opacity-0 md:group-focus-within:opacity-100 md:group-hover:opacity-100">
        {doc.status === "failed" && doc.error?.code !== "no_extractable_text" && (
          <Hint label="Reprocess">
            <Button variant="ghost" size="icon-xs" onClick={() => reprocess.mutate(doc.id)} aria-label={`Reprocess ${doc.title}`}>
              <RotateCw />
            </Button>
          </Hint>
        )}
        <Hint label="Remove">
          <Button variant="ghost" size="icon-xs" onClick={() => onRemove(doc)} aria-label={`Remove ${doc.title}`}>
            <Trash2 />
          </Button>
        </Hint>
      </div>
    </li>
  );
});

export function DocumentList({ className }: { className?: string }) {
  const { documents, ready, isLoading, error, refetch } = useDocuments();
  const selectedIds = useDocumentsStore((s) => s.selectedIds);
  const setSelected = useDocumentsStore((s) => s.setSelected);
  const [removing, setRemoving] = useState<PaperDocument | null>(null);

  if (isLoading)
    return (
      <div className={cn("space-y-2 p-2", className)}>
        {[0, 1, 2].map((i) => (
          <Skeleton key={i} className="h-9" />
        ))}
      </div>
    );
  if (error) return <ErrorState error={error} onRetry={() => refetch()} className="m-2" />;
  if (!documents.length)
    return <p className={cn("px-3 py-4 text-center text-xs text-muted-foreground", className)}>No papers yet. Upload PDFs to begin.</p>;

  const allSelected = ready.length > 0 && selectedIds.length === ready.length;

  return (
    <div className={className}>
      {ready.length > 0 && (
        <div className="flex items-center justify-between px-2 pb-1 text-xs text-muted-foreground">
          <label className="flex cursor-pointer items-center gap-2">
            <Checkbox
              checked={allSelected ? true : selectedIds.length ? "indeterminate" : false}
              onCheckedChange={() => setSelected(allSelected ? [] : ready.map((d) => d.id))}
              aria-label="Select all papers"
            />
            {selectedIds.length ? `${selectedIds.length} selected` : "Select all"}
          </label>
        </div>
      )}
      <ul className="space-y-0.5">
        {documents.map((d) => (
          <DocumentRow key={d.id} doc={d} selected={selectedIds.includes(d.id)} onRemove={setRemoving} />
        ))}
      </ul>
      <RemovePaperDialog doc={removing} onOpenChange={(o) => !o && setRemoving(null)} />
    </div>
  );
}

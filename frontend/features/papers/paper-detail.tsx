"use client";

import { useState } from "react";
import Link from "next/link";
import { ArrowLeft, ChevronDown, ExternalLink, RotateCw, Trash2 } from "lucide-react";
import { useRouter } from "next/navigation";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/shared/error-state";
import { PageContainer } from "@/components/shared/page";
import { useDocument, useReprocessDocument } from "@/hooks/use-documents";
import { apiUrl } from "@/services/api";
import { authorsLabel, cn, formatBytes, formatDuration, formatNumber } from "@/lib/utils";
import { DocumentStatusBadge } from "./document-status";
import { PaperSummary } from "./paper-summary";
import { RemovePaperDialog } from "./remove-paper-dialog";

function Stat({ label, value }: { label: string; value: React.ReactNode }) {
  return (
    <div className="rounded-md border bg-card px-3 py-2">
      <p className="text-[11px] uppercase tracking-wide text-muted-foreground">{label}</p>
      <p className="text-sm font-medium tabular">{value}</p>
    </div>
  );
}

export function PaperDetail({ id }: { id: string }) {
  const { data: doc, isLoading, error, refetch } = useDocument(id);
  const reprocess = useReprocessDocument();
  const router = useRouter();
  const [removing, setRemoving] = useState(false);
  const [showRefs, setShowRefs] = useState(false);

  if (isLoading)
    return (
      <PageContainer className="space-y-3">
        <Skeleton className="h-8 w-2/3" />
        <Skeleton className="h-24" />
      </PageContainer>
    );
  if (error || !doc)
    return (
      <PageContainer>
        <ErrorState error={error ?? new Error("Paper not found")} onRetry={() => refetch()} />
      </PageContainer>
    );

  return (
    <PageContainer className="max-w-3xl space-y-4">
      <Link href="/workspace" className="inline-flex items-center gap-1 text-xs text-muted-foreground hover:text-foreground">
        <ArrowLeft className="size-3" /> Workspace
      </Link>

      <header className="space-y-2">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <h1 className="min-w-0 flex-1 text-lg font-semibold leading-snug tracking-tight">{doc.title}</h1>
          <div className="flex gap-1.5">
            {doc.status === "ready" && (
              <Button size="sm" variant="outline" asChild>
                <a href={apiUrl(`/api/documents/${doc.id}/file`)} target="_blank" rel="noreferrer">
                  <ExternalLink /> Open PDF
                </a>
              </Button>
            )}
            <Button size="sm" variant="outline" onClick={() => reprocess.mutate(doc.id)} disabled={reprocess.isPending || doc.status === "processing"}>
              <RotateCw /> Reprocess
            </Button>
            <Button size="sm" variant="outline" onClick={() => setRemoving(true)}>
              <Trash2 /> Remove
            </Button>
          </div>
        </div>
        <p className="text-sm text-muted-foreground">
          {authorsLabel(doc.authors, 6)}
          {doc.year ? ` · ${doc.year}` : ""}
        </p>
        <div className="flex flex-wrap items-center gap-1.5">
          <DocumentStatusBadge status={doc.status} />
          {doc.used_ocr && <Badge variant="outline">OCR</Badge>}
          {doc.keywords.map((k) => (
            <Badge key={k} variant="secondary">
              {k}
            </Badge>
          ))}
        </div>
        {doc.status === "failed" && doc.error && <ErrorState error={new Error(doc.error.message)} title={`Processing failed (${doc.error.code})`} />}
      </header>

      <div className="grid grid-cols-2 gap-2 sm:grid-cols-4">
        <Stat label="Pages" value={doc.page_count} />
        <Stat label="Chunks" value={formatNumber(doc.num_chunks)} />
        <Stat label="Tokens" value={formatNumber(doc.num_tokens)} />
        <Stat label="References" value={doc.num_references} />
        <Stat label="Size" value={formatBytes(doc.size_bytes)} />
        <Stat label="Processing" value={formatDuration(doc.processing_ms)} />
      </div>

      {doc.abstract && (
        <section className="rounded-lg border bg-card p-3.5">
          <h2 className="mb-1 text-sm font-medium">Abstract</h2>
          <p className="text-sm leading-relaxed text-muted-foreground">{doc.abstract}</p>
        </section>
      )}

      <PaperSummary documentId={doc.id} ready={doc.status === "ready"} />

      {doc.sections.length > 0 && (
        <section className="rounded-lg border bg-card">
          <h2 className="border-b px-3.5 py-2.5 text-sm font-medium">Detected sections</h2>
          <ul className="divide-y text-sm">
            {doc.sections.map((s, i) => (
              <li key={`${s.name}-${i}`} className="flex items-center justify-between px-3.5 py-1.5">
                <span>{s.name}</span>
                <span className="text-xs text-muted-foreground tabular">
                  p.{s.page_start}
                  {s.page_end > s.page_start ? `–${s.page_end}` : ""} · {s.num_chunks} chunks
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {doc.references.length > 0 && (
        <section className="rounded-lg border bg-card">
          <button onClick={() => setShowRefs((s) => !s)} className="flex w-full items-center justify-between px-3.5 py-2.5 text-sm font-medium" aria-expanded={showRefs}>
            Extracted references ({doc.references.length})
            <ChevronDown className={cn("size-4 transition-transform", showRefs && "rotate-180")} />
          </button>
          {showRefs && (
            <ol className="list-decimal space-y-1 border-t px-3.5 py-3 pl-8 text-xs text-muted-foreground">
              {doc.references.map((r, i) => (
                <li key={i}>{r}</li>
              ))}
            </ol>
          )}
        </section>
      )}

      <RemovePaperDialog
        doc={removing ? doc : null}
        onOpenChange={setRemoving}
        onRemoved={() => router.push("/workspace")}
      />
    </PageContainer>
  );
}

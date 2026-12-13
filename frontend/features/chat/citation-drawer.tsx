"use client";

import { useState } from "react";
import { ExternalLink, FileText, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Dialog, DialogClose, DialogDescription, DialogTitle, SheetContent } from "@/components/ui/dialog";
import { Badge } from "@/components/ui/badge";
import { ErrorState } from "@/components/shared/error-state";
import { useCitationDetail } from "@/hooks/use-citation";
import { apiUrl } from "@/services/api";
import { authorsLabel } from "@/lib/utils";
import { useUiStore } from "@/stores/ui-store";
import { X } from "lucide-react";

export function CitationDrawer() {
  const citation = useUiStore((s) => s.activeCitation);
  const close = useUiStore((s) => s.closeCitation);
  const [showPdf, setShowPdf] = useState<number | null>(null);
  const { data, isLoading, error, refetch } = useCitationDetail(citation?.id ?? null);

  const pdfOpen = citation != null && showPdf === citation.id;
  const pdfUrl = data ? `${apiUrl(data.file_url)}#page=${data.page}` : null;

  return (
    <Dialog open={!!citation} onOpenChange={(o) => !o && close()}>
      <SheetContent side="right" className={pdfOpen ? "w-[min(96vw,44rem)]" : undefined}>
        <header className="flex items-start gap-2 border-b px-4 py-3">
          <FileText className="mt-0.5 size-4 shrink-0 text-brand" />
          <div className="min-w-0 flex-1">
            <DialogTitle className="text-sm leading-snug">{citation?.document_title}</DialogTitle>
            <DialogDescription className="mt-0.5 text-xs">
              {citation && `${authorsLabel(citation.authors, 3)}${citation.year ? ` · ${citation.year}` : ""}`}
            </DialogDescription>
            <div className="mt-1.5 flex flex-wrap gap-1">
              {citation && (
                <>
                  <Badge variant="brand">
                    p.{citation.page}
                    {citation.page_end > citation.page ? `–${citation.page_end}` : ""}
                  </Badge>
                  <Badge variant="outline">{citation.section}</Badge>
                  <Badge variant="outline">similarity {citation.score.toFixed(3)}</Badge>
                </>
              )}
            </div>
          </div>
          <DialogClose asChild>
            <Button variant="ghost" size="icon-sm" aria-label="Close source">
              <X />
            </Button>
          </DialogClose>
        </header>

        <div className="scrollbar-thin min-h-0 flex-1 space-y-3 overflow-y-auto p-4">
          {isLoading && (
            <p className="flex items-center gap-2 text-sm text-muted-foreground">
              <Loader2 className="size-4 animate-spin" /> Loading passage…
            </p>
          )}
          {error && <ErrorState error={error} onRetry={() => refetch()} />}
          {data && (
            <>
              <div>
                <p className="mb-1 text-[11px] font-medium uppercase tracking-wide text-muted-foreground">Cited passage</p>
                <blockquote className="whitespace-pre-wrap rounded-md border-l-2 border-brand bg-muted/50 p-3 text-sm leading-relaxed">{data.text}</blockquote>
              </div>
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant={pdfOpen ? "secondary" : "default"} onClick={() => setShowPdf(pdfOpen ? null : data.id)}>
                  <FileText /> {pdfOpen ? "Hide PDF" : `Open PDF at page ${data.page}`}
                </Button>
                {pdfUrl && (
                  <Button size="sm" variant="outline" asChild>
                    <a href={pdfUrl} target="_blank" rel="noreferrer">
                      <ExternalLink /> New tab
                    </a>
                  </Button>
                )}
              </div>
              {pdfOpen && pdfUrl && (
                <iframe key={pdfUrl} src={pdfUrl} title={`${data.document_title} — page ${data.page}`} className="h-[62dvh] w-full rounded-md border bg-muted" />
              )}
            </>
          )}
        </div>
      </SheetContent>
    </Dialog>
  );
}

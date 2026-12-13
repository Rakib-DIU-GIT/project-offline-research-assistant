"use client";

import { AlertCircle, CheckCircle2, Copy, FileText, Loader2, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Progress } from "@/components/ui/progress";
import { formatBytes, cn } from "@/lib/utils";
import { useDocuments } from "@/hooks/use-documents";
import { useUploadStore, type UploadItem } from "@/stores/upload-store";

function Row({ item }: { item: UploadItem }) {
  const dismiss = useUploadStore((s) => s.dismiss);
  const { documents } = useDocuments();
  const doc = item.documentId ? documents.find((d) => d.id === item.documentId) : undefined;
  // After the upload itself succeeded, reflect the real processing status of the document.
  const phase = item.phase === "accepted" && doc?.status === "failed" ? "failed" : item.phase;
  const icon = {
    uploading: <Loader2 className="size-3.5 animate-spin text-brand" />,
    accepted: <CheckCircle2 className="size-3.5 text-success" />,
    duplicate: <Copy className="size-3.5 text-warning" />,
    rejected: <AlertCircle className="size-3.5 text-destructive" />,
    failed: <AlertCircle className="size-3.5 text-destructive" />,
  }[phase];

  const label =
    item.phase === "uploading"
      ? `${Math.round(item.progress * 100)}%`
      : item.phase === "accepted"
        ? doc?.status === "ready"
          ? `Ready · ${doc.num_chunks} chunks`
          : doc?.status === "failed"
            ? (doc.error?.message ?? "Processing failed")
            : "Uploaded — processing"
        : (item.message ?? item.phase);

  return (
    <li className="flex items-center gap-2 rounded-md border bg-card px-2.5 py-1.5">
      <FileText className="size-3.5 shrink-0 text-muted-foreground" />
      <div className="min-w-0 flex-1">
        <div className="flex items-center justify-between gap-2">
          <p className="truncate text-xs font-medium">{item.filename}</p>
          <span className="shrink-0 text-[11px] text-muted-foreground">{formatBytes(item.size)}</span>
        </div>
        {item.phase === "uploading" ? (
          <Progress value={item.progress * 100} className="mt-1 h-1" />
        ) : (
          <p className={cn("truncate text-[11px]", phase === "rejected" || phase === "failed" ? "text-destructive" : "text-muted-foreground")}>
            {label}
          </p>
        )}
      </div>
      {icon}
      {item.phase !== "uploading" && (
        <Button variant="ghost" size="icon-xs" aria-label={`Dismiss ${item.filename}`} onClick={() => dismiss(item.id)}>
          <X />
        </Button>
      )}
    </li>
  );
}

export function UploadList({ className }: { className?: string }) {
  const items = useUploadStore((s) => s.items);
  const clear = useUploadStore((s) => s.clearFinished);
  if (!items.length) return null;
  return (
    <div className={className}>
      <ul className="space-y-1" aria-label="Upload queue">
        {items.slice(0, 8).map((i) => (
          <Row key={i.id} item={i} />
        ))}
      </ul>
      {items.some((i) => i.phase !== "uploading") && (
        <button className="mt-1 text-[11px] text-muted-foreground hover:text-foreground" onClick={clear}>
          Clear finished
        </button>
      )}
    </div>
  );
}

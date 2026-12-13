import { AlertCircle, CheckCircle2, Clock, Loader2 } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import type { DocumentStatus } from "@/types/api";

const CONFIG: Record<DocumentStatus, { label: string; variant: "success" | "brand" | "destructive" | "secondary"; icon: React.ReactNode }> = {
  ready: { label: "Ready", variant: "success", icon: <CheckCircle2 /> },
  processing: { label: "Processing", variant: "brand", icon: <Loader2 className="animate-spin" /> },
  queued: { label: "Queued", variant: "secondary", icon: <Clock /> },
  failed: { label: "Failed", variant: "destructive", icon: <AlertCircle /> },
};

export function DocumentStatusBadge({ status }: { status: DocumentStatus }) {
  const c = CONFIG[status];
  return (
    <Badge variant={c.variant}>
      {c.icon}
      {c.label}
    </Badge>
  );
}

export function DocumentStatusIcon({ status, className }: { status: DocumentStatus; className?: string }) {
  switch (status) {
    case "ready":
      return <CheckCircle2 className={className ?? "size-3.5 text-success"} aria-label="Ready" />;
    case "processing":
      return <Loader2 className={className ?? "size-3.5 animate-spin text-brand"} aria-label="Processing" />;
    case "queued":
      return <Clock className={className ?? "size-3.5 text-muted-foreground"} aria-label="Queued" />;
    default:
      return <AlertCircle className={className ?? "size-3.5 text-destructive"} aria-label="Failed" />;
  }
}

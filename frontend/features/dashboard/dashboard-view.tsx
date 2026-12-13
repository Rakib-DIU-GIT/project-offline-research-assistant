"use client";

import { Boxes, FileText, Layers, ScanText } from "lucide-react";
import { PageContainer, PageHeader, Section } from "@/components/shared/page";
import { ErrorState } from "@/components/shared/error-state";
import { AnalysisHistory } from "@/features/analysis/analysis-history";
import { UploadDropzone } from "@/features/upload/upload-dropzone";
import { useDocuments } from "@/hooks/use-documents";
import { useSystemStatus } from "@/hooks/use-system-status";
import { formatNumber } from "@/lib/utils";
import { Skeleton } from "@/components/ui/skeleton";
import { Analytics } from "./analytics";

function Tile({ icon: Icon, label, value, hint }: { icon: React.ComponentType<{ className?: string }>; label: string; value: React.ReactNode; hint?: string }) {
  return (
    <div className="rounded-lg border bg-card px-3.5 py-3">
      <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
        <Icon className="size-3.5" /> {label}
      </div>
      <p className="mt-1 text-xl font-semibold tracking-tight tabular">{value}</p>
      {hint && <p className="text-[11px] text-muted-foreground">{hint}</p>}
    </div>
  );
}

export function DashboardView() {
  const { documents, ready, isLoading, error, refetch } = useDocuments();
  const { data: status } = useSystemStatus();
  const tokens = ready.reduce((n, d) => n + d.num_tokens, 0);
  const chunks = ready.reduce((n, d) => n + d.num_chunks, 0);

  return (
    <PageContainer className="max-w-5xl space-y-4">
      <PageHeader title="Dashboard" description="Your offline research collection at a glance." />
      {error && <ErrorState error={error} onRetry={() => refetch()} />}

      {isLoading ? (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          {[0, 1, 2, 3].map((i) => (
            <Skeleton key={i} className="h-[4.5rem]" />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <Tile icon={FileText} label="Papers ready" value={ready.length} hint={documents.length !== ready.length ? `${documents.length} uploaded` : undefined} />
          <Tile icon={Layers} label="Chunks" value={formatNumber(chunks)} />
          <Tile icon={ScanText} label="Tokens" value={formatNumber(tokens)} />
          <Tile icon={Boxes} label="Vectors indexed" value={formatNumber(status?.index.vectors)} hint={status?.embedding.model} />
        </div>
      )}

      <Analytics documents={documents} />

      <div className="grid gap-4 lg:grid-cols-2">
        <Section title="Add papers">
          <div className="p-3.5">
            <UploadDropzone compact />
          </div>
        </Section>
        <Section title="Recent analyses">
          <AnalysisHistory limit={6} compact />
        </Section>
      </div>
    </PageContainer>
  );
}

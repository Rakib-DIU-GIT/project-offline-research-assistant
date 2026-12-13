"use client";

import { useTheme } from "next-themes";
import { CheckCircle2, CircleSlash, Monitor, Moon, ShieldCheck, Sun, XCircle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Badge } from "@/components/ui/badge";
import { Skeleton } from "@/components/ui/skeleton";
import { ErrorState } from "@/components/shared/error-state";
import { PageContainer, PageHeader, Section } from "@/components/shared/page";
import { ClearHistoryButton } from "@/features/analysis/clear-history-button";
import { useWorkspaceSummary } from "@/hooks/use-workspace";
import { formatBytes } from "@/lib/utils";
import { useUiStore } from "@/stores/ui-store";
import { useSystemStatus } from "@/hooks/use-system-status";
import { cn } from "@/lib/utils";
import { useSettingsStore } from "@/stores/settings-store";
import type { SystemStatus } from "@/types/api";

function Row({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <div className="flex items-start justify-between gap-4 border-b px-3.5 py-2.5 text-sm last:border-0">
      <span className="text-muted-foreground">{label}</span>
      <span className="min-w-0 text-right font-medium break-words">{children}</span>
    </div>
  );
}

function State({ ok, yes, no }: { ok: boolean; yes: string; no: string }) {
  return ok ? (
    <Badge variant="success">
      <CheckCircle2 /> {yes}
    </Badge>
  ) : (
    <Badge variant="destructive">
      <XCircle /> {no}
    </Badge>
  );
}

function Code({ children }: { children: React.ReactNode }) {
  return <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground">{children}</code>;
}

function Models({ s }: { s: SystemStatus }) {
  return (
    <div className="space-y-4">
      <Section title="Embedding model (sentence-transformers)">
        <Row label="Model">{s.embedding.model}</Row>
        <Row label="Status">
          <State ok={s.embedding.available} yes={s.embedding.loaded ? "Loaded" : "Available locally"} no="Not found locally" />
        </Row>
        {s.embedding.dimension && <Row label="Dimension">{s.embedding.dimension}</Row>}
        {s.embedding.device && <Row label="Device">{s.embedding.device}</Row>}
        {s.embedding.error && (
          <p className="px-3.5 pb-3 text-xs text-destructive">
            {s.embedding.error} — run <Code>python scripts/download_models.py</Code> once while online.
          </p>
        )}
      </Section>
      <Section title="Language model (Ollama)">
        <Row label="Model">{s.llm.model}</Row>
        <Row label="Server">
          <State ok={s.llm.reachable} yes={`Running · ${s.llm.base_url}`} no="Not reachable" />
        </Row>
        <Row label="Model installed">
          <State ok={s.llm.model_available} yes="Yes" no="No" />
        </Row>
        {(!s.llm.reachable || !s.llm.model_available) && (
          <div className="space-y-1 px-3.5 pb-3 text-xs text-muted-foreground">
            {s.llm.error && <p className="text-destructive">{s.llm.error}</p>}
            <p>
              1. <Code>ollama serve</Code>
            </p>
            <p>
              2. <Code>ollama pull {s.llm.model}</Code> (needs internet once)
            </p>
          </div>
        )}
      </Section>
      <Section title="OCR for scanned PDFs">
        <Row label="Engine">{s.ocr.engine}</Row>
        <Row label="Enabled">{s.ocr.enabled ? "Yes" : "No (OCR_ENABLED=false)"}</Row>
        <Row label="Installed">
          <State ok={s.ocr.available} yes="Available" no="Not installed" />
        </Row>
        {s.ocr.enabled && !s.ocr.available && (
          <p className="px-3.5 pb-3 text-xs text-muted-foreground">
            Scanned PDFs are rejected until Tesseract is installed (<Code>brew install tesseract</Code>).
          </p>
        )}
      </Section>
      <Section title="Pipeline configuration (read-only — set in .env)">
        <Row label="Chunk size / overlap">
          {s.config.chunk_size} / {s.config.chunk_overlap} tokens
        </Row>
        <Row label="Top-K / min similarity">
          {s.config.top_k} / {s.config.min_score}
        </Row>
        <Row label="Context budget">{s.config.max_context_tokens} tokens</Row>
        <Row label="Max upload">{s.config.max_upload_mb} MB</Row>
        <Row label="Index">
          {s.index.vectors} vectors · {s.index.documents_ready}/{s.index.documents_total} papers ready
        </Row>
      </Section>
    </div>
  );
}

function DataSection() {
  const { data } = useWorkspaceSummary();
  const openReset = useUiStore((s) => s.setResetDialogOpen);
  return (
    <Section title="Your data">
      <div className="space-y-3 p-3.5">
        <p className="text-sm text-muted-foreground">
          {data
            ? `${data.documents} paper${data.documents === 1 ? "" : "s"} (${formatBytes(data.storage_bytes)}), ${data.vectors} embeddings, ${data.analyses} saved analyses, ${data.evaluation_runs} evaluation runs — all stored on this computer.`
            : "Loading…"}
        </p>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" onClick={() => openReset(true)}>
            Start a new research…
          </Button>
          <ClearHistoryButton />
        </div>
        <p className="text-xs text-muted-foreground">Finished one topic? “Start a new research” removes the old papers, results and chat in one step. Downloaded AI models are kept.</p>
      </div>
    </Section>
  );
}

export function SettingsView() {
  const { theme, setTheme } = useTheme();
  const topK = useSettingsStore((s) => s.topK);
  const setTopK = useSettingsStore((s) => s.setTopK);
  const { data, isLoading, error, refetch } = useSystemStatus();

  const themes = [
    { id: "light", label: "Light", icon: Sun },
    { id: "dark", label: "Dark", icon: Moon },
    { id: "system", label: "System", icon: Monitor },
  ];

  return (
    <PageContainer className="max-w-2xl space-y-4">
      <PageHeader title="Settings" description="Appearance, retrieval preferences and local model status." />

      <Section title="Privacy">
        <div className="flex items-start gap-2.5 p-3.5 text-sm">
          <ShieldCheck className="mt-0.5 size-4 shrink-0 text-success" />
          <p className="text-muted-foreground">
            PDFs, embeddings, indexes and answers stay on this computer. The app calls no cloud AI service
            {data ? (
              <>
                {" "}
                and the backend is running in <strong className="text-foreground">{data.offline_mode ? "offline mode (model downloads blocked)" : "online-allowed mode"}</strong>
              </>
            ) : null}
            .
          </p>
        </div>
      </Section>

      <Section title="Appearance">
        <div className="flex gap-2 p-3.5" role="radiogroup" aria-label="Theme">
          {themes.map(({ id, label, icon: Icon }) => (
            <Button key={id} role="radio" aria-checked={theme === id} variant={theme === id ? "secondary" : "outline"} size="sm" onClick={() => setTheme(id)} className={cn(theme === id && "ring-1 ring-brand")}>
              <Icon /> {label}
            </Button>
          ))}
        </div>
      </Section>

      <DataSection />

      <Section title="Retrieval">
        <div className="flex flex-wrap items-center justify-between gap-3 p-3.5">
          <div>
            <p className="text-sm font-medium">Passages retrieved per chat question</p>
            <p className="text-xs text-muted-foreground">Leave empty to use the backend default{data ? ` (${data.config.top_k})` : ""}.</p>
          </div>
          <div className="flex items-center gap-2">
            <Input
              type="number"
              min={1}
              max={20}
              value={topK ?? ""}
              placeholder={data ? String(data.config.top_k) : "default"}
              onChange={(e) => {
                const v = e.target.value === "" ? null : Math.max(1, Math.min(20, Number(e.target.value)));
                setTopK(v);
              }}
              className="w-20"
              aria-label="Top K"
            />
            {topK != null && (
              <Button size="xs" variant="ghost" onClick={() => setTopK(null)}>
                <CircleSlash /> Reset
              </Button>
            )}
          </div>
        </div>
      </Section>

      <h2 className="pt-2 text-sm font-semibold">Local models</h2>
      {isLoading && <Skeleton className="h-40" />}
      {error && <ErrorState error={error} onRetry={() => refetch()} />}
      {data && <Models s={data} />}
    </PageContainer>
  );
}

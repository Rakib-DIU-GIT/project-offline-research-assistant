"use client";

import { motion } from "framer-motion";
import { cn, formatNumber } from "@/lib/utils";
import { meta, type StageView } from "@/lib/pipeline";
import { Progress } from "@/components/ui/progress";
import { Badge } from "@/components/ui/badge";
import type { StageId } from "@/types/api";
import type * as M from "./types";

const Block = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <div className={cn("rounded-md border bg-muted/40 p-2 text-[11px] leading-relaxed", className)}>{children}</div>
);
const Label = ({ children }: { children: React.ReactNode }) => (
  <p className="mb-1 text-[10px] font-medium uppercase tracking-wide text-muted-foreground">{children}</p>
);
const Mono = ({ children, className }: { children: React.ReactNode; className?: string }) => (
  <p className={cn("line-clamp-4 break-words font-mono text-[11px] text-muted-foreground", className)}>{children}</p>
);

function Extraction({ view }: { view: StageView }) {
  const m = meta<M.ExtractionMeta>(view);
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap gap-1">
        {m.title && <Badge variant="outline" className="max-w-full truncate">{m.title}</Badge>}
        {m.year && <Badge variant="outline">{m.year}</Badge>}
        {m.pages != null && <Badge variant="outline">{m.pages} pages</Badge>}
        {m.references_found ? <Badge variant="outline">{m.references_found} refs</Badge> : null}
        {m.keywords?.slice(0, 4).map((k) => <Badge key={k} variant="secondary">{k}</Badge>)}
      </div>
      {m.text_preview && (
        <Block>
          <Label>Extracted text</Label>
          <Mono>{m.text_preview}</Mono>
        </Block>
      )}
    </div>
  );
}

function Cleaning({ view }: { view: StageView }) {
  const m = meta<M.CleaningMeta>(view);
  return (
    <div className="space-y-1.5">
      <div className="flex flex-wrap gap-1">
        <Badge variant="outline">{formatNumber(m.headers_footers_removed)} headers/footers removed</Badge>
        <Badge variant="outline">{formatNumber(m.hyphenations_fixed)} hyphenations fixed</Badge>
      </div>
      <div className="grid grid-cols-2 gap-1.5">
        <Block><Label>Before</Label><Mono className="line-clamp-5">{m.sample_before}</Mono></Block>
        <Block><Label>After</Label><Mono className="line-clamp-5">{m.sample_after}</Mono></Block>
      </div>
    </div>
  );
}

function Tokenization({ view }: { view: StageView }) {
  const m = meta<M.TokenizationMeta>(view);
  return (
    <div className="space-y-1.5">
      {m.tokenizer && <p className="truncate text-[11px] text-muted-foreground">Tokenizer · {m.tokenizer}</p>}
      <div className="flex flex-wrap gap-0.5">
        {m.sample_tokens?.slice(0, 40).map((t, i) => (
          <motion.span
            key={`${t}-${i}`}
            initial={{ opacity: 0, y: 3 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: Math.min(i * 0.012, 0.4) }}
            className="rounded border bg-muted/60 px-1 font-mono text-[10px]"
          >
            {t}
          </motion.span>
        ))}
      </div>
    </div>
  );
}

function Chunking({ view }: { view: StageView }) {
  const m = meta<M.ChunkingMeta>(view);
  return (
    <div className="space-y-1">
      <p className="text-[11px] text-muted-foreground">
        size {m.chunk_size} · overlap {m.chunk_overlap} tokens
      </p>
      {m.preview?.map((c, i) => (
        <motion.div key={c.index} initial={{ opacity: 0, x: -6 }} animate={{ opacity: 1, x: 0 }} transition={{ delay: i * 0.05 }}>
          <Block>
            <div className="mb-0.5 flex items-center gap-1.5 text-[10px] text-muted-foreground">
              <span className="font-mono">#{c.index}</span>
              <span>p.{c.page}</span>
              <span className="truncate">{c.section}</span>
              <span className="ml-auto">{c.tokens} tok</span>
            </div>
            <Mono className="line-clamp-2">{c.text}</Mono>
          </Block>
        </motion.div>
      ))}
    </div>
  );
}

function Embedding({ view }: { view: StageView }) {
  const m = meta<M.EmbeddingMeta>(view);
  const p = view.progress;
  const running = view.status === "running";
  const sample = m.sample_vector ?? [];
  const max = Math.max(0.0001, ...sample.map((v) => Math.abs(v)));
  return (
    <div className="space-y-1.5">
      {p && p.total > 0 && (
        <div>
          <Progress value={(p.current / p.total) * 100} className="h-1.5" />
          <p className="mt-1 text-[11px] text-muted-foreground tabular">
            {formatNumber(p.current)} / {formatNumber(p.total)} chunks embedded
          </p>
        </div>
      )}
      {running && !p && <div className="h-1.5 overflow-hidden rounded-full bg-muted"><div className="h-full w-1/3 animate-[slide_1.2s_ease-in-out_infinite] rounded-full bg-brand" /></div>}
      {sample.length > 0 && (
        <Block>
          <Label>Vector sample (first {sample.length} of {m.dimension} dims)</Label>
          <div className="flex h-8 items-center gap-1" aria-hidden>
            {sample.map((v, i) => (
              <motion.div
                key={i}
                initial={{ scaleY: 0 }}
                animate={{ scaleY: 1 }}
                transition={{ delay: i * 0.04, type: "spring", stiffness: 300, damping: 24 }}
                className="flex h-full flex-1 items-center"
                style={{ originY: 0.5 }}
              >
                <div
                  className={cn("w-full rounded-sm", v >= 0 ? "bg-brand/70" : "bg-chart-4/70")}
                  style={{ height: `${Math.max(8, (Math.abs(v) / max) * 100)}%` }}
                />
              </motion.div>
            ))}
          </div>
          <p className="mt-1 text-[10px] text-muted-foreground">
            {m.model} · {m.device}
          </p>
        </Block>
      )}
    </div>
  );
}

function Indexing({ view }: { view: StageView }) {
  const m = meta<M.IndexingMeta>(view);
  return (
    <div className="flex flex-wrap gap-1">
      <Badge variant="outline">{m.index_type}</Badge>
      <Badge variant="outline">+{formatNumber(m.added)} vectors</Badge>
      <Badge variant="outline">{formatNumber(m.total_vectors)} in index</Badge>
    </div>
  );
}

function Reused({ view }: { view: StageView }) {
  const m = meta<M.ReusedMeta>(view);
  return (
    <div className="flex flex-wrap gap-1">
      {m.embedding_model && <Badge variant="outline">{m.embedding_model}</Badge>}
      {m.tokens != null && <Badge variant="outline">{formatNumber(m.tokens)} tokens</Badge>}
      {m.index_vectors != null && <Badge variant="outline">{formatNumber(m.index_vectors)} vectors</Badge>}
    </div>
  );
}

function Retrieval({ view }: { view: StageView }) {
  const m = meta<M.RetrievalMeta>(view);
  const hits = m.results ?? [];
  const live = view.live as { query?: string; hits?: number };
  return (
    <div className="space-y-1.5">
      {view.status === "running" && (
        <p className="text-[11px] text-muted-foreground">
          {view.progress?.label ?? "Searching"}
          {live.hits != null ? ` · ${live.hits} hits` : ""}
        </p>
      )}
      {hits.length > 0 && (
        <p className="text-[11px] text-muted-foreground">
          threshold {m.threshold?.toFixed(2)} · top-{m.top_k}
        </p>
      )}
      <ul className="space-y-1">
        {hits.slice(0, 8).map((h, i) => (
          <motion.li
            key={h.chunk_id}
            initial={{ opacity: 0, y: 4 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.04 }}
            className={cn("rounded-md border p-1.5", h.selected ? "border-brand/40 bg-brand-soft/40" : "opacity-60")}
          >
            <div className="flex items-center gap-1.5 text-[10px]">
              <span className="truncate font-medium">{h.document_title}</span>
              <span className="text-muted-foreground">p.{h.page}</span>
              <span className="ml-auto font-mono tabular">{h.score.toFixed(3)}</span>
            </div>
            <div className="relative my-1 h-1 rounded-full bg-muted">
              <motion.div
                className={cn("h-full rounded-full", h.selected ? "bg-brand" : "bg-muted-foreground/50")}
                initial={{ width: 0 }}
                animate={{ width: `${Math.max(2, Math.min(100, h.score * 100))}%` }}
                transition={{ duration: 0.5, delay: i * 0.04 }}
              />
              {m.threshold != null && (
                <span className="absolute -top-0.5 h-2 w-px bg-foreground/60" style={{ left: `${Math.min(100, m.threshold * 100)}%` }} title="similarity threshold" />
              )}
            </div>
            <Mono className="line-clamp-2 text-[10px]">{h.snippet}</Mono>
          </motion.li>
        ))}
      </ul>
      {hits.length > 8 && <p className="text-[10px] text-muted-foreground">+{hits.length - 8} more candidates</p>}
    </div>
  );
}

function Context({ view }: { view: StageView }) {
  const m = meta<M.ContextMeta>(view);
  const pct = m.budget_tokens ? Math.min(100, ((m.context_tokens ?? 0) / m.budget_tokens) * 100) : 0;
  return (
    <div className="space-y-1.5">
      <div>
        <Progress value={pct} className="h-1.5" indicatorClassName="bg-chart-2" />
        <p className="mt-1 text-[11px] text-muted-foreground tabular">
          {formatNumber(m.context_tokens)} / {formatNumber(m.budget_tokens)} token budget{m.truncated ? " · truncated" : ""}
        </p>
      </div>
      <ul className="space-y-0.5">
        {m.sources?.slice(0, 10).map((s) => (
          <li key={s.chunk_id} className="flex items-center gap-1.5 text-[11px]">
            <span className="rounded bg-brand-soft px-1 font-mono text-[10px] text-brand">{s.ref}</span>
            <span className="truncate">{s.document_title}</span>
            <span className="ml-auto shrink-0 text-muted-foreground">p.{s.page}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}

function Generation({ view, tokenText }: { view: StageView; tokenText: string }) {
  const m = meta<M.GenerationMeta>(view);
  const running = view.status === "running";
  const p = view.progress;
  const tail = tokenText.length > 360 ? `…${tokenText.slice(-360)}` : tokenText;
  return (
    <div className="space-y-1.5">
      {p && p.total > 0 && <Progress value={(p.current / p.total) * 100} className="h-1.5" />}
      {m.model && <p className="text-[11px] text-muted-foreground">{m.model}</p>}
      {tail && (
        <Block>
          <Label>Model output</Label>
          <p className="max-h-28 overflow-hidden whitespace-pre-wrap break-words font-mono text-[11px] text-foreground/80">
            {tail}
            {running && <span className="ml-0.5 inline-block h-3 w-1 translate-y-0.5 animate-pulse bg-brand" />}
          </p>
        </Block>
      )}
    </div>
  );
}

function Validation({ view }: { view: StageView }) {
  const m = meta<M.ValidationMeta>(view);
  const cells: [string, number | string | null | undefined, string?][] = [
    ["valid", m.citations_valid, "text-success"],
    ["removed", m.citations_removed, m.citations_removed ? "text-destructive" : undefined],
    ["unsupported", m.unsupported_sentences, m.unsupported_sentences ? "text-warning" : undefined],
    ["faithfulness", m.faithfulness != null ? m.faithfulness.toFixed(2) : "—"],
  ];
  return (
    <div className="grid grid-cols-4 gap-1">
      {cells.map(([label, value, tone]) => (
        <Block key={label} className="text-center">
          <p className={cn("text-sm font-semibold tabular", tone)}>{value ?? 0}</p>
          <p className="text-[10px] text-muted-foreground">{label}</p>
        </Block>
      ))}
    </div>
  );
}

export function StageDetails({ id, view, tokenText }: { id: StageId; view: StageView; tokenText: string }) {
  if (view.status === "reused") return <Reused view={view} />;
  switch (id) {
    case "extraction": return view.status === "completed" ? <Extraction view={view} /> : null;
    case "cleaning": return view.status === "completed" ? <Cleaning view={view} /> : null;
    case "tokenization": return view.status === "completed" ? <Tokenization view={view} /> : null;
    case "chunking": return view.status === "completed" ? <Chunking view={view} /> : null;
    case "embedding": return <Embedding view={view} />;
    case "indexing": return view.status === "completed" ? <Indexing view={view} /> : null;
    case "retrieval": return <Retrieval view={view} />;
    case "context": return view.status === "completed" ? <Context view={view} /> : null;
    case "generation": return <Generation view={view} tokenText={tokenText} />;
    case "validation": return view.status === "completed" ? <Validation view={view} /> : null;
    default: return null;
  }
}

export function hasDetails(id: StageId, view: StageView): boolean {
  if (view.status === "reused") return true;
  if (view.status === "pending" || view.status === "skipped" || view.status === "failed") return false;
  if (id === "ingestion" || id === "completed") return false;
  if (view.status === "running") return ["embedding", "retrieval", "generation"].includes(id);
  return true;
}

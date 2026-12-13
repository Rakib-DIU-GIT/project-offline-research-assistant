"use client";

import { Fragment, memo, useMemo } from "react";
import ReactMarkdown, { defaultUrlTransform, type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { cn } from "@/lib/utils";
import type { CitationMap } from "@/types/api";
import { CitationChip } from "./citation-chip";

const MARKER = /\[(S\d+)\]/g;

/** `[S1]` → markdown link `cite:S1` so the renderer can swap in a clickable chip. */
export function linkifyCitations(text: string): string {
  return text.replace(MARKER, "[$1](cite:$1)");
}

/** Plain-text version used for export / copy: unknown markers dropped, known ones kept. */
export function stripUnknownMarkers(text: string, citations: CitationMap): string {
  return text.replace(MARKER, (m, ref) => (citations[ref] ? m : ""));
}

function buildComponents(citations: CitationMap): Components {
  return {
    a({ href, children }) {
      if (href?.startsWith("cite:")) {
        const ref = href.slice(5);
        const citation = citations[ref];
        // A marker without backing source metadata is never rendered.
        return citation ? <CitationChip refId={ref} citation={citation} /> : <Fragment />;
      }
      return (
        <a href={href} target="_blank" rel="noreferrer noopener" className="text-brand underline underline-offset-2">
          {children}
        </a>
      );
    },
    p: ({ children }) => <p className="my-2 first:mt-0 last:mb-0">{children}</p>,
    ul: ({ children }) => <ul className="my-2 list-disc space-y-1 pl-5">{children}</ul>,
    ol: ({ children }) => <ol className="my-2 list-decimal space-y-1 pl-5">{children}</ol>,
    h1: ({ children }) => <h3 className="mb-1 mt-4 text-base font-semibold">{children}</h3>,
    h2: ({ children }) => <h3 className="mb-1 mt-4 text-base font-semibold">{children}</h3>,
    h3: ({ children }) => <h4 className="mb-1 mt-3 text-sm font-semibold">{children}</h4>,
    h4: ({ children }) => <h5 className="mb-1 mt-3 text-sm font-medium">{children}</h5>,
    strong: ({ children }) => <strong className="font-semibold">{children}</strong>,
    blockquote: ({ children }) => <blockquote className="my-2 border-l-2 pl-3 text-muted-foreground">{children}</blockquote>,
    code: ({ children }) => <code className="rounded bg-muted px-1 py-0.5 font-mono text-[0.85em]">{children}</code>,
    table: ({ children }) => (
      <div className="my-2 overflow-x-auto">
        <table className="w-full border-collapse text-sm">{children}</table>
      </div>
    ),
    th: ({ children }) => <th className="border-b px-2 py-1 text-left font-medium">{children}</th>,
    td: ({ children }) => <td className="border-b px-2 py-1 align-top">{children}</td>,
  };
}

export const CitedMarkdown = memo(function CitedMarkdown({
  text,
  citations,
  className,
}: {
  text: string;
  citations: CitationMap;
  className?: string;
}) {
  const components = useMemo(() => buildComponents(citations), [citations]);
  const source = useMemo(() => linkifyCitations(text), [text]);
  return (
    <div className={cn("break-words text-sm leading-relaxed", className)}>
      <ReactMarkdown remarkPlugins={[remarkGfm]} components={components} urlTransform={(url) => (url.startsWith("cite:") ? url : defaultUrlTransform(url))}>
        {source}
      </ReactMarkdown>
    </div>
  );
});

/** Inline text with [S#] chips (no markdown block structure) — for table cells and cards. */
export function CitedInline({ text, citations, className }: { text: string; citations: CitationMap; className?: string }) {
  const parts = useMemo(() => text.split(/(\[S\d+\])/g), [text]);
  return (
    <span className={className}>
      {parts.map((part, i) => {
        const m = /^\[(S\d+)\]$/.exec(part);
        if (!m) return <Fragment key={i}>{part}</Fragment>;
        const c = citations[m[1]];
        return c ? <CitationChip key={i} refId={m[1]} citation={c} /> : null;
      })}
    </span>
  );
}

import { stripUnknownMarkers } from "@/components/shared/cited-markdown";
import type { CitationMap, LiteratureReviewResult } from "@/types/api";

export function literatureReviewToMarkdown(r: LiteratureReviewResult): string {
  const body = r.sections.map((s) => `## ${s.heading}\n\n${stripUnknownMarkers(s.body, r.citations)}`).join("\n\n");
  return `# ${r.title}\n\n${body}\n\n${sourcesMarkdown(r.citations)}\n`;
}

export function sourcesMarkdown(citations: CitationMap): string {
  const lines = Object.entries(citations).map(
    ([ref, c]) => `- **[${ref}]** ${c.document_title}${c.year ? ` (${c.year})` : ""}, p.${c.page}${c.section ? `, ${c.section}` : ""}`,
  );
  return lines.length ? `## Sources\n\n${lines.join("\n")}` : "";
}

export function downloadText(filename: string, text: string, mime = "text/markdown") {
  const url = URL.createObjectURL(new Blob([text], { type: `${mime};charset=utf-8` }));
  const a = document.createElement("a");
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

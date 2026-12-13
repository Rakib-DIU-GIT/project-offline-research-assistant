import type { AnalysisKind } from "@/types/api";

export const qk = {
  documents: ["documents"] as const,
  document: (id: string) => ["documents", id] as const,
  system: ["system", "status"] as const,
  analyses: (kind?: AnalysisKind) => ["analyses", kind ?? "all"] as const,
  analysisRoot: ["analyses"] as const,
  analysis: (id: string | null) => ["analysis", id] as const,
  citation: (id: number | null) => ["citation", id] as const,
  evalRuns: ["evaluation", "runs"] as const,
  evalRun: (id: string | null) => ["evaluation", "run", id] as const,
  evalAggregate: ["evaluation", "aggregate"] as const,
  workspace: ["workspace", "summary"] as const,
  ratings: ["evaluation", "ratings"] as const,
};

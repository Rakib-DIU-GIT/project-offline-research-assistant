"use client";

import { useRef, useState } from "react";
import { FileJson, Play } from "lucide-react";
import { useMutation } from "@tanstack/react-query";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Switch } from "@/components/ui/switch";
import { Section } from "@/components/shared/page";
import { evaluationApi } from "@/services/evaluation";
import { errorMessage } from "@/services/api";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { EvaluationDataset } from "@/types/api";
import { parseDataset, parseKValues } from "./dataset";

export function RunForm() {
  const fileRef = useRef<HTMLInputElement>(null);
  const [dataset, setDataset] = useState<EvaluationDataset | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [ks, setKs] = useState("1, 3, 5");
  const [generation, setGeneration] = useState(false);

  const run = useMutation({
    mutationFn: (body: Parameters<typeof evaluationApi.run>[0]) => evaluationApi.run(body),
    onSuccess: ({ analysis_id }) => {
      useAnalysisStore.getState().track("evaluation", analysis_id);
      toast.success("Evaluation started — follow it in the pipeline panel");
    },
    onError: (e) => toast.error("Could not start evaluation", { description: errorMessage(e) }),
  });

  const kValues = parseKValues(ks);

  const onFile = async (file?: File) => {
    if (!file) return;
    const { dataset: d, error: err } = parseDataset(await file.text());
    setDataset(d ?? null);
    setError(err ?? null);
    if (fileRef.current) fileRef.current.value = "";
  };

  return (
    <Section title="Run an evaluation">
      <div className="space-y-3 p-3.5">
        <p className="text-xs text-muted-foreground">
          Upload a manually prepared test set (JSON). Relevance judgements refer to the papers you have uploaded; metrics are computed from real retrieval and generation runs only.
        </p>
        <div className="flex flex-wrap items-center gap-2">
          <Button size="sm" variant="outline" onClick={() => fileRef.current?.click()}>
            <FileJson /> {dataset ? "Replace dataset" : "Choose dataset (.json)"}
          </Button>
          <input ref={fileRef} data-testid="dataset-input" type="file" accept="application/json,.json" className="sr-only" onChange={(e) => void onFile(e.target.files?.[0])} />
          {dataset && (
            <span className="text-sm">
              <strong>{dataset.name}</strong> · {dataset.questions.length} questions
            </span>
          )}
        </div>
        {error && (
          <p role="alert" className="text-xs text-destructive">
            {error}
          </p>
        )}
        <div className="flex flex-wrap items-end gap-4">
          <label className="space-y-1 text-xs text-muted-foreground">
            K values
            <Input value={ks} onChange={(e) => setKs(e.target.value)} className="w-32" aria-invalid={!kValues} aria-label="K values" />
          </label>
          <label className="flex items-center gap-2 pb-1.5 text-sm">
            <Switch checked={generation} onCheckedChange={setGeneration} aria-label="Run generation" />
            <span>
              Also evaluate generated answers
              <span className="block text-xs text-muted-foreground">Needs the local LLM; adds faithfulness and citation accuracy.</span>
            </span>
          </label>
        </div>
        <Button variant="brand" disabled={!dataset || !kValues || run.isPending} onClick={() => dataset && kValues && run.mutate({ dataset, k_values: kValues, run_generation: generation })}>
          <Play /> {run.isPending ? "Starting…" : "Run evaluation"}
        </Button>
      </div>
    </Section>
  );
}

import { ShieldCheck } from "lucide-react";
import { Hint } from "@/components/ui/tooltip";
import type { ValidationReport } from "@/types/api";

/** Compact citation-validation line. Faithfulness is a grounding *proxy*, labelled as such. */
export function ValidationSummary({ v }: { v: ValidationReport }) {
  return (
    <p className="flex flex-wrap items-center gap-x-3 gap-y-1 text-xs text-muted-foreground">
      <span className="inline-flex items-center gap-1">
        <ShieldCheck className="size-3.5 text-success" />
        {v.citations_valid}/{v.citations_found} citations verified
      </span>
      {v.citations_removed > 0 && <span className="text-warning">{v.citations_removed} unsupported removed</span>}
      {v.unsupported_sentences > 0 && <span>{v.unsupported_sentences} weakly grounded sentence{v.unsupported_sentences === 1 ? "" : "s"}</span>}
      {v.faithfulness != null && (
        <Hint label="Share of checked sentences whose cited passage is semantically close to them. A proxy, not a human judgement.">
          <span className="cursor-help underline decoration-dotted underline-offset-2">grounding {v.faithfulness.toFixed(2)}</span>
        </Hint>
      )}
    </p>
  );
}

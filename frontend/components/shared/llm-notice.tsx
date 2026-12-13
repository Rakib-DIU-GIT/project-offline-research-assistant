import { Cpu } from "lucide-react";
import type { SystemStatus } from "@/types/api";

/** Honest notice when generation cannot run. Retrieval and indexing keep working without the LLM. */
export function LlmNotice({ status }: { status?: SystemStatus }) {
  if (!status || (status.llm.reachable && status.llm.model_available)) return null;
  const missingModel = status.llm.reachable && !status.llm.model_available;
  return (
    <div role="status" className="flex items-start gap-2 rounded-md border border-warning/40 bg-warning-soft px-2.5 py-2 text-xs">
      <Cpu className="mt-0.5 size-3.5 shrink-0 text-warning" />
      <p className="text-muted-foreground">
        {missingModel ? (
          <>
            Local model <span className="font-mono text-foreground">{status.llm.model}</span> is not installed. Run{" "}
            <code className="rounded bg-muted px-1 font-mono text-foreground">ollama pull {status.llm.model}</code>.
          </>
        ) : (
          <>
            Local LLM (Ollama) is not running. Start it with <code className="rounded bg-muted px-1 font-mono text-foreground">ollama serve</code>, then{" "}
            <code className="rounded bg-muted px-1 font-mono text-foreground">ollama pull {status.llm.model}</code>. Answers cannot be generated until then.
          </>
        )}
      </p>
    </div>
  );
}

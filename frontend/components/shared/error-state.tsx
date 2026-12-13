import { AlertTriangle } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ApiError, errorMessage } from "@/services/api";
import { cn } from "@/lib/utils";

export function ErrorState({
  error,
  onRetry,
  className,
  title = "Something went wrong",
}: {
  error: unknown;
  onRetry?: () => void;
  className?: string;
  title?: string;
}) {
  const unreachable = error instanceof ApiError && error.code === "backend_unreachable";
  return (
    <div role="alert" className={cn("flex items-start gap-2.5 rounded-lg border border-destructive/30 bg-destructive-soft p-3 text-sm", className)}>
      <AlertTriangle className="mt-0.5 size-4 shrink-0 text-destructive" />
      <div className="min-w-0 flex-1">
        <p className="font-medium text-destructive">{unreachable ? "Backend not reachable" : title}</p>
        <p className="mt-0.5 break-words text-muted-foreground">{errorMessage(error)}</p>
        {((error instanceof ApiError && error.code.startsWith("llm_")) || (typeof error === "object" && !!error && "code" in error && String((error as { code: unknown }).code).startsWith("llm_"))) && (
          <p className="mt-1 text-xs text-muted-foreground">
            Retrieval still works without the model. See <span className="font-medium">Settings → Local models</span> for setup.
          </p>
        )}
      </div>
      {onRetry && (
        <Button size="xs" variant="outline" onClick={onRetry}>
          Retry
        </Button>
      )}
    </div>
  );
}

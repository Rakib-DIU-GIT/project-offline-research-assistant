"use client";

import Link from "next/link";
import { Files, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Hint } from "@/components/ui/tooltip";
import { useScope } from "@/hooks/use-scope";
import { useUiStore } from "@/stores/ui-store";
import { cn } from "@/lib/utils";

/** Shows which papers an analysis will cover; selection itself is made in the sidebar list. */
export function ScopeBar({ className, min = 1 }: { className?: string; min?: number }) {
  const scope = useScope();
  const setUpload = useUiStore((s) => s.setUploadDialogOpen);
  const short = scope.hasPapers && scope.docs.length < min;
  return (
    <div className={cn("flex flex-wrap items-center gap-2 text-xs text-muted-foreground", className)}>
      <Files className="size-3.5" />
      <span className={cn(short && "text-warning")}>
        {scope.label}
        {short && ` — need at least ${min}`}
      </span>
      {scope.hasPapers && (
        <Hint label="Tick papers in the sidebar to narrow the scope">
          <Link href="/workspace" className="underline-offset-2 hover:text-foreground hover:underline">
            change
          </Link>
        </Hint>
      )}
      {!scope.hasPapers && !scope.isLoading && (
        <Button size="xs" variant="outline" onClick={() => setUpload(true)}>
          <Upload /> Upload papers
        </Button>
      )}
    </div>
  );
}

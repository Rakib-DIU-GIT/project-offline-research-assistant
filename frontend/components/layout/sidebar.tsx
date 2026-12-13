"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Plus, Sparkles } from "lucide-react";
import { Button } from "@/components/ui/button";
import { NAV_ITEMS } from "@/lib/nav";
import { cn } from "@/lib/utils";
import { DocumentList } from "@/features/papers/document-list";
import { PapersMenu } from "@/features/papers/papers-menu";
import { useUiStore } from "@/stores/ui-store";
import { useSystemStatus } from "@/hooks/use-system-status";

export function Sidebar({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const setUploadOpen = useUiStore((s) => s.setUploadDialogOpen);
  const { data: status, isError } = useSystemStatus();

  return (
    <div className="flex h-full min-h-0 flex-col bg-sidebar">
      <div className="flex h-12 shrink-0 items-center gap-2 px-3.5">
        <div className="flex size-6 items-center justify-center rounded-md bg-brand text-brand-foreground">
          <Sparkles className="size-3.5" />
        </div>
        <span className="text-sm font-semibold tracking-tight">Research Assistant</span>
      </div>

      <nav aria-label="Primary" className="space-y-0.5 px-2 pb-2">
        {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
          const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
          return (
            <Link
              key={href}
              href={href}
              onClick={onNavigate}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex h-7 items-center gap-2 rounded-md px-2 text-[13px] text-muted-foreground transition-colors hover:bg-accent hover:text-foreground",
                active && "bg-accent font-medium text-foreground",
              )}
            >
              <Icon className="size-4" />
              {label}
            </Link>
          );
        })}
      </nav>

      <div className="flex min-h-0 flex-1 flex-col border-t">
        <div className="flex items-center justify-between px-3.5 pb-1 pt-2.5">
          <h2 className="text-xs font-medium uppercase tracking-wide text-muted-foreground">Papers</h2>
          <div className="flex items-center gap-0.5">
            <Button size="xs" variant="outline" onClick={() => setUploadOpen(true)}>
              <Plus /> Upload
            </Button>
            <PapersMenu />
          </div>
        </div>
        <DocumentList className="scrollbar-thin min-h-0 flex-1 overflow-y-auto px-1.5 pb-2" />
      </div>

      <div className="shrink-0 border-t px-3.5 py-2 text-[11px] text-muted-foreground">
        <p className="flex items-center gap-1.5">
          <span className={cn("size-1.5 rounded-full", isError ? "bg-destructive" : status?.llm.reachable ? "bg-success" : "bg-warning")} />
          {isError ? "Backend offline" : status ? (status.llm.reachable ? `Local LLM · ${status.llm.model}` : "Local LLM not running") : "Connecting…"}
        </p>
        <p className="mt-0.5">All processing stays on this device</p>
      </div>
    </div>
  );
}

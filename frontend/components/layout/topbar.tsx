"use client";

import { usePathname } from "next/navigation";
import { Menu, PanelRight, Upload } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Hint } from "@/components/ui/tooltip";
import { titleForPath } from "@/lib/nav";
import { cn } from "@/lib/utils";
import { usePipelineStore } from "@/stores/pipeline-store";
import { useUiStore } from "@/stores/ui-store";
import { ThemeToggle } from "./theme-toggle";

export function Topbar() {
  const pathname = usePathname();
  const setMobileNav = useUiStore((s) => s.setMobileNavOpen);
  const setUploadOpen = useUiStore((s) => s.setUploadDialogOpen);
  const pipelineOpen = useUiStore((s) => s.pipelineOpen);
  const togglePipeline = useUiStore((s) => s.togglePipeline);
  const setMobilePipeline = useUiStore((s) => s.setMobilePipelineOpen);
  const running = usePipelineStore((s) => s.state.status === "running");

  const onPipeline = () => {
    if (window.matchMedia("(min-width: 1280px)").matches) togglePipeline();
    else setMobilePipeline(true);
  };

  return (
    <header className="flex h-12 shrink-0 items-center gap-2 border-b bg-background/80 px-3 backdrop-blur">
      <Button variant="ghost" size="icon" className="lg:hidden" aria-label="Open navigation" onClick={() => setMobileNav(true)}>
        <Menu className="size-4" />
      </Button>
      <h1 className="truncate text-sm font-medium">{titleForPath(pathname)}</h1>
      <div className="ml-auto flex items-center gap-1">
        <Button size="sm" variant="outline" onClick={() => setUploadOpen(true)} className="hidden sm:inline-flex">
          <Upload /> Upload
        </Button>
        <Button size="icon" variant="ghost" className="sm:hidden" aria-label="Upload papers" onClick={() => setUploadOpen(true)}>
          <Upload className="size-4" />
        </Button>
        <ThemeToggle />
        <Hint label="NLP pipeline">
          <Button
            variant="ghost"
            size="icon"
            aria-label="Toggle NLP pipeline panel"
            aria-pressed={pipelineOpen}
            onClick={onPipeline}
            className={cn("relative", pipelineOpen && "xl:bg-accent")}
          >
            <PanelRight className="size-4" />
            {running && <span className="absolute right-1.5 top-1.5 size-1.5 animate-pulse rounded-full bg-brand" />}
          </Button>
        </Hint>
      </div>
    </header>
  );
}

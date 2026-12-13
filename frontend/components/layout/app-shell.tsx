"use client";

import { Suspense } from "react";
import { motion } from "framer-motion";
import { Dialog, DialogDescription, DialogTitle, SheetContent } from "@/components/ui/dialog";
import { CitationDrawer } from "@/features/chat/citation-drawer";
import { PipelinePanel } from "@/features/pipeline/pipeline-panel";
import { UploadDialog } from "@/features/upload/upload-dialog";
import { ResetWorkspaceDialog } from "@/features/workspace/reset-dialog";
import { usePipelineStream } from "@/hooks/use-pipeline-stream";
import { useUiStore } from "@/stores/ui-store";
import { Sidebar } from "./sidebar";
import { Topbar } from "./topbar";
import { ReconcileChat } from "@/features/chat/reconcile-chat";

export function AppShell({ children }: { children: React.ReactNode }) {
  usePipelineStream();
  const mobileNavOpen = useUiStore((s) => s.mobileNavOpen);
  const setMobileNavOpen = useUiStore((s) => s.setMobileNavOpen);
  const mobilePipelineOpen = useUiStore((s) => s.mobilePipelineOpen);
  const setMobilePipelineOpen = useUiStore((s) => s.setMobilePipelineOpen);
  const pipelineOpen = useUiStore((s) => s.pipelineOpen);

  return (
    <div className="flex h-dvh w-full overflow-hidden">
      <aside className="hidden w-64 shrink-0 border-r lg:block" aria-label="Sidebar">
        <Suspense fallback={<div className="h-full bg-sidebar" />}>
          <Sidebar />
        </Suspense>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col">
        <Suspense fallback={<div className="h-12 shrink-0 border-b" />}>
          <Topbar />
        </Suspense>
        <main className="scrollbar-thin min-h-0 flex-1 overflow-y-auto overflow-x-hidden">{children}</main>
      </div>

      <motion.aside
        aria-label="NLP pipeline"
        initial={false}
        animate={{ width: pipelineOpen ? 368 : 0 }}
        transition={{ type: "spring", stiffness: 420, damping: 42 }}
        className="hidden shrink-0 overflow-hidden border-l xl:block"
        aria-hidden={!pipelineOpen}
        inert={!pipelineOpen}
      >
        <div className="h-full w-[368px]">
          <PipelinePanel />
        </div>
      </motion.aside>

      <Dialog open={mobileNavOpen} onOpenChange={setMobileNavOpen}>
        <SheetContent side="left" className="p-0">
          <DialogTitle className="sr-only">Navigation</DialogTitle>
          <DialogDescription className="sr-only">Navigate between pages and manage papers</DialogDescription>
          <Suspense fallback={null}>
            <Sidebar onNavigate={() => setMobileNavOpen(false)} />
          </Suspense>
        </SheetContent>
      </Dialog>

      <Dialog open={mobilePipelineOpen} onOpenChange={setMobilePipelineOpen}>
        <SheetContent side="right" className="w-[min(94vw,26rem)] p-0">
          <DialogTitle className="sr-only">NLP pipeline</DialogTitle>
          <DialogDescription className="sr-only">Live NLP processing pipeline</DialogDescription>
          <PipelinePanel onClose={() => setMobilePipelineOpen(false)} />
        </SheetContent>
      </Dialog>

      <UploadDialog />
      <ResetWorkspaceDialog />
      <CitationDrawer />
      <ReconcileChat />
    </div>
  );
}

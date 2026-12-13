"use client";

import { Eraser } from "lucide-react";
import { Button } from "@/components/ui/button";
import { AnalysisHistory } from "@/features/analysis/analysis-history";
import { ClearHistoryButton } from "@/features/analysis/clear-history-button";
import { useUiStore } from "@/stores/ui-store";
import { AnalysisToolbar } from "@/features/analysis/analysis-toolbar";
import { PageContainer, PageHeader, Section } from "@/components/shared/page";
import { UploadDropzone } from "@/features/upload/upload-dropzone";
import { PapersTable } from "./papers-table";

export function WorkspaceView() {
  const openReset = useUiStore((s) => s.setResetDialogOpen);
  return (
    <PageContainer className="max-w-4xl space-y-4">
      <PageHeader
        title="Research workspace"
        description="Upload papers, pick the ones to analyse, then run an analysis. Processing is visible live on the right."
        actions={
          <Button variant="outline" size="sm" onClick={() => openReset(true)}>
            <Eraser /> Start a new research
          </Button>
        }
      />
      <UploadDropzone />
      <AnalysisToolbar />
      <Section title="Paper collection">
        <PapersTable />
      </Section>
      <Section title="Previous analyses" action={<ClearHistoryButton />}>
        <AnalysisHistory />
      </Section>
    </PageContainer>
  );
}

"use client";

import { useCallback } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { toast } from "sonner";
import { uploadFiles } from "@/services/upload";
import { errorMessage } from "@/services/api";
import { qk } from "@/lib/query-keys";
import { useUploadStore, type UploadItem } from "@/stores/upload-store";
import { useAnalysisStore } from "@/stores/analysis-store";

let seq = 0;

export function validatePdf(file: File, maxMb: number): string | null {
  if (!/\.pdf$/i.test(file.name) && file.type !== "application/pdf") return "Only PDF files are supported";
  if (file.size === 0) return "File is empty";
  if (file.size > maxMb * 1024 * 1024) return `Larger than ${maxMb} MB`;
  return null;
}

export function useUpload(maxMb: number) {
  const qc = useQueryClient();

  return useCallback(
    async (files: File[]) => {
      const store = useUploadStore.getState();
      const valid: { file: File; id: string }[] = [];
      const rows: UploadItem[] = [];

      for (const file of files) {
        const id = `up-${Date.now().toString(36)}-${seq++}`;
        const problem = validatePdf(file, maxMb);
        rows.push({
          id,
          filename: file.name,
          size: file.size,
          phase: problem ? "rejected" : "uploading",
          progress: 0,
          message: problem ?? undefined,
        });
        if (!problem) valid.push({ file, id });
      }
      store.add(rows);
      if (!valid.length) return;

      const ids = valid.map((v) => v.id);
      try {
        const res = await uploadFiles(
          valid.map((v) => v.file),
          (p) => useUploadStore.getState().patch(ids, { progress: p }),
        );
        let firstJob: string | null = null;
        res.results.forEach((r, i) => {
          const rowId = valid[i]?.id;
          if (!rowId) return;
          if (r.outcome === "accepted") {
            firstJob ??= r.document?.ingest_job_id ?? null;
            store.update(rowId, { phase: "accepted", progress: 1, documentId: r.document?.id });
          } else if (r.outcome === "duplicate") {
            store.update(rowId, { phase: "duplicate", progress: 1, documentId: r.document?.id, message: "Already uploaded" });
          } else {
            store.update(rowId, { phase: "rejected", message: r.error?.message ?? "Rejected" });
          }
        });
        if (firstJob) useAnalysisStore.getState().setActive(firstJob);
        await Promise.all([
          qc.invalidateQueries({ queryKey: qk.documents }),
          qc.invalidateQueries({ queryKey: qk.system }),
        ]);
      } catch (e) {
        useUploadStore.getState().patch(ids, { phase: "failed", message: errorMessage(e) });
        toast.error("Upload failed", { description: errorMessage(e) });
      }
    },
    [maxMb, qc],
  );
}

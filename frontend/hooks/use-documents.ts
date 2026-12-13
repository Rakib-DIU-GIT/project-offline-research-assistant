"use client";

import { useEffect, useMemo } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useQuery } from "@/lib/use-query";
import { toast } from "sonner";
import { documentsApi } from "@/services/documents";
import { errorMessage } from "@/services/api";
import { qk } from "@/lib/query-keys";
import { useDocumentsStore } from "@/stores/documents-store";
import { useAnalysisStore } from "@/stores/analysis-store";
import type { PaperDocument } from "@/types/api";

const POLL_MS = 1500;

export const isProcessing = (d: PaperDocument) => d.status === "queued" || d.status === "processing";

export function useDocuments() {
  const query = useQuery({
    queryKey: qk.documents,
    queryFn: documentsApi.list,
    refetchInterval: (q) => (q.state.data?.some(isProcessing) ? POLL_MS : false),
  });
  const prune = useDocumentsStore((s) => s.prune);

  const documents = useMemo(() => query.data ?? [], [query.data]);
  const ready = useMemo(() => documents.filter((d) => d.status === "ready"), [documents]);

  // Keep the selection consistent with the server: removed / failed / reprocessing docs cannot stay selected.
  useEffect(() => {
    if (query.data) prune(ready.map((d) => d.id));
  }, [query.data, ready, prune]);

  return { ...query, documents, ready };
}

export function useDocument(id: string) {
  return useQuery({
    queryKey: qk.document(id),
    queryFn: () => documentsApi.get(id),
    refetchInterval: (q) => (q.state.data && isProcessing(q.state.data) ? POLL_MS : false),
  });
}

/** Ready documents the user ticked in the sidebar; resolved against the server list. */
export function useSelectedDocuments() {
  const { ready, ...rest } = useDocuments();
  const selectedIds = useDocumentsStore((s) => s.selectedIds);
  const selected = useMemo(() => ready.filter((d) => selectedIds.includes(d.id)), [ready, selectedIds]);
  return { ...rest, ready, selected };
}

export function useDeleteDocument() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: documentsApi.remove,
    onSuccess: async (_, id) => {
      useDocumentsStore.setState((s) => ({ selectedIds: s.selectedIds.filter((x) => x !== id) }));
      qc.removeQueries({ queryKey: qk.document(id) });
      await Promise.all([
        qc.invalidateQueries({ queryKey: qk.documents }),
        qc.invalidateQueries({ queryKey: qk.system }),
      ]);
      toast.success("Paper removed");
    },
    onError: (e) => toast.error("Could not remove paper", { description: errorMessage(e) }),
  });
}

export function useReprocessDocument() {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: documentsApi.reprocess,
    onSuccess: async (doc) => {
      useDocumentsStore.setState((s) => ({ selectedIds: s.selectedIds.filter((x) => x !== doc.id) }));
      if (doc.ingest_job_id) useAnalysisStore.getState().setActive(doc.ingest_job_id);
      await qc.invalidateQueries({ queryKey: qk.documents });
    },
    onError: (e) => toast.error("Could not reprocess paper", { description: errorMessage(e) }),
  });
}

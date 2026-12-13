"use client";

import { useQuery } from "@/lib/use-query";
import { analysisApi } from "@/services/analysis";
import { qk } from "@/lib/query-keys";

export function useCitationDetail(id: number | null) {
  return useQuery({
    queryKey: qk.citation(id),
    queryFn: () => analysisApi.citation(id as number),
    enabled: id != null,
    staleTime: Infinity,
  });
}

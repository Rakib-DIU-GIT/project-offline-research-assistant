"use client";

import { useQuery } from "@/lib/use-query";
import { systemApi } from "@/services/system";
import { qk } from "@/lib/query-keys";

export function useSystemStatus() {
  return useQuery({
    queryKey: qk.system,
    queryFn: systemApi.status,
    refetchInterval: 15_000,
    retry: false,
  });
}

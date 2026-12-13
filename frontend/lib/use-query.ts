"use client";

import { useQuery as useRqQuery, type QueryKey, type UseQueryOptions, type UseQueryResult } from "@tanstack/react-query";
import { useHydrated } from "@/hooks/use-hydrated";

/**
 * useQuery that behaves as "loading" during hydration even when the cache already holds data.
 * Next streams some route segments after others hydrate; without this a late-hydrating segment would see
 * data fetched by an earlier one and render markup that differs from the server HTML (hydration mismatch).
 */
export function useQuery<TQueryFnData, TError = Error, TData = TQueryFnData, TKey extends QueryKey = QueryKey>(
  options: UseQueryOptions<TQueryFnData, TError, TData, TKey>,
): UseQueryResult<TData, TError> {
  const hydrated = useHydrated();
  const result = useRqQuery(options);
  if (hydrated) return result;
  return {
    ...result,
    data: undefined,
    error: null,
    isError: false,
    isSuccess: false,
    isPending: true,
    isLoading: true,
    isFetching: true,
    status: "pending",
  } as unknown as UseQueryResult<TData, TError>;
}

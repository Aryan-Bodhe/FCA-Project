/**
 * A very small data-fetching hook.
 *
 * This app has five endpoints and the expensive one (the trace) is already
 * cached server-side, so a full query library would be more machinery than the
 * problem needs. What is actually required is: don't refetch what we already
 * have, don't apply a stale response after the inputs changed, and expose a
 * retry. That is what this does, in one file.
 */
import { useCallback, useEffect, useRef, useState } from "react";

import { ApiError } from "./client";

export interface QueryState<T> {
  data: T | undefined;
  error: ApiError | undefined;
  loading: boolean;
  /** Re-run the fetch, bypassing the cache. */
  refetch: () => void;
}

const cache = new Map<string, unknown>();

/** Drop everything cached. Used by tests. */
export function clearQueryCache(): void {
  cache.clear();
}

/**
 * Run `fetcher` whenever `key` changes, caching the result under that key.
 * A `null` key means "nothing to fetch yet" and leaves the hook idle.
 */
export function useQuery<T>(key: string | null, fetcher: () => Promise<T>): QueryState<T> {
  const [, forceRender] = useState(0);
  const [state, setState] = useState<{
    key: string | null;
    data: T | undefined;
    error: ApiError | undefined;
    loading: boolean;
  }>(() => ({
    key,
    data: key !== null ? (cache.get(key) as T | undefined) : undefined,
    error: undefined,
    loading: key !== null && !cache.has(key),
  }));

  // Keep the latest fetcher without making it a dependency: callers pass an
  // inline closure, which would otherwise re-run the effect on every render.
  const fetcherRef = useRef(fetcher);
  fetcherRef.current = fetcher;

  const attempt = useRef(0);

  const run = useCallback(
    (cacheKey: string, useCache: boolean) => {
      if (useCache && cache.has(cacheKey)) {
        setState({ key: cacheKey, data: cache.get(cacheKey) as T, error: undefined, loading: false });
        return;
      }

      const ticket = ++attempt.current;
      setState((previous) => ({
        key: cacheKey,
        data: previous.key === cacheKey ? previous.data : undefined,
        error: undefined,
        loading: true,
      }));

      fetcherRef.current().then(
        (data) => {
          cache.set(cacheKey, data);
          if (ticket === attempt.current) {
            setState({ key: cacheKey, data, error: undefined, loading: false });
          }
        },
        (error: unknown) => {
          if (ticket !== attempt.current) return; // a newer request superseded this one
          setState({
            key: cacheKey,
            data: undefined,
            error:
              error instanceof ApiError
                ? error
                : new ApiError(error instanceof Error ? error.message : String(error), 0),
            loading: false,
          });
        },
      );
    },
    [],
  );

  useEffect(() => {
    if (key === null) {
      setState({ key: null, data: undefined, error: undefined, loading: false });
      return;
    }
    run(key, true);
  }, [key, run]);

  const refetch = useCallback(() => {
    if (key === null) return;
    cache.delete(key);
    forceRender((n) => n + 1);
    run(key, false);
  }, [key, run]);

  return {
    data: state.key === key ? state.data : undefined,
    error: state.key === key ? state.error : undefined,
    loading: state.loading,
    refetch,
  };
}

import { useState, useEffect, useCallback, useRef } from 'react';

interface UsePollingOptions<T> {
  fetcher: () => Promise<T>;
  interval?: number;
  enabled?: boolean;
  shouldStop?: (data: T) => boolean;
  onUpdate?: (data: T) => void;
  /**
   * When this value changes, cached data is cleared and any in-flight
   * response for the previous key is discarded. Pass selectedTaskId here.
   */
  resetKey?: string | null;
}

export function usePolling<T>({
  fetcher,
  interval = 2000,
  enabled = true,
  shouldStop,
  onUpdate,
  resetKey,
}: UsePollingOptions<T>) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const [isPolling, setIsPolling] = useState(false);
  const timeoutRef = useRef<number | null>(null);
  const mountedRef = useRef(true);
  // Incremented whenever we want to discard in-flight responses (task switch, etc.)
  const generationRef = useRef(0);

  // Store latest callbacks/config in refs so poll() never needs to be recreated
  const fetcherRef = useRef(fetcher);
  const shouldStopRef = useRef(shouldStop);
  const onUpdateRef = useRef(onUpdate);
  const intervalRef = useRef(interval);
  fetcherRef.current = fetcher;
  shouldStopRef.current = shouldStop;
  onUpdateRef.current = onUpdate;
  intervalRef.current = interval;

  // When resetKey changes (task switch / new-chat), clear stale data and
  // invalidate any in-flight request so it won't overwrite the cleared state.
  useEffect(() => {
    generationRef.current += 1;
    setData(null);
  }, [resetKey]);

  // poll is created once — stable reference, reads latest values via refs
  const poll = useCallback(async () => {
    if (!mountedRef.current) return;

    const gen = generationRef.current;

    try {
      const result = await fetcherRef.current();
      if (!mountedRef.current || generationRef.current !== gen) return;

      setData(result);
      setError(null);
      onUpdateRef.current?.(result);

      if (shouldStopRef.current?.(result)) {
        setIsPolling(false);
        return;
      }

      timeoutRef.current = window.setTimeout(poll, intervalRef.current);
    } catch (err) {
      if (!mountedRef.current || generationRef.current !== gen) return;
      setError(err as Error);
      timeoutRef.current = window.setTimeout(poll, intervalRef.current);
    }
  }, []); // no deps — uses refs for everything

  useEffect(() => {
    mountedRef.current = true;
    return () => {
      mountedRef.current = false;
    };
  }, []);

  useEffect(() => {
    if (!enabled) {
      setIsPolling(false);
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
        timeoutRef.current = null;
      }
      return;
    }

    // Cancel any pending timeout from a previous chain before starting fresh
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }

    setIsPolling(true);
    poll();

    return () => {
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
        timeoutRef.current = null;
      }
    };
  }, [enabled, poll]);

  const stopPolling = useCallback(() => {
    setIsPolling(false);
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
      timeoutRef.current = null;
    }
  }, []);

  return { data, error, isPolling, stopPolling };
}
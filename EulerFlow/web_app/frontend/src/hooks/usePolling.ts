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

  // When resetKey changes (task switch / new-chat), clear stale data and
  // invalidate any in-flight request so it won't overwrite the cleared state.
  useEffect(() => {
    generationRef.current += 1;
    setData(null);
  }, [resetKey]);

  const poll = useCallback(async () => {
    if (!mountedRef.current || !enabled) return;

    const gen = generationRef.current;

    try {
      const result = await fetcher();
      if (!mountedRef.current || generationRef.current !== gen) return;

      setData(result);
      setError(null);
      onUpdate?.(result);

      if (shouldStop?.(result)) {
        setIsPolling(false);
        return;
      }

      timeoutRef.current = window.setTimeout(poll, interval);
    } catch (err) {
      if (!mountedRef.current || generationRef.current !== gen) return;
      setError(err as Error);
      timeoutRef.current = window.setTimeout(poll, interval);
    }
  }, [fetcher, interval, enabled, shouldStop, onUpdate]);

  useEffect(() => {
    mountedRef.current = true;

    if (enabled) {
      setIsPolling(true);
      poll();
    }

    return () => {
      mountedRef.current = false;
      if (timeoutRef.current) {
        clearTimeout(timeoutRef.current);
      }
    };
  }, [enabled, poll]);

  const stopPolling = useCallback(() => {
    setIsPolling(false);
    if (timeoutRef.current) {
      clearTimeout(timeoutRef.current);
    }
  }, []);

  return { data, error, isPolling, stopPolling };
}

import { useQuery } from '@tanstack/react-query';
import { useCallback, useEffect, useRef } from 'react';
import { getTrajectory } from '../api/trajectory';
import { useEventStream } from './useEventStream';
import type { Trajectory } from '../types/trajectory';
import type { TaskStatus } from '../types/task';

const ACTIVE: TaskStatus[] = ['running', 'pending'];

interface Result {
  trajectory: Trajectory | null;
  isLoading: boolean;
  refetch: () => void;
}

/**
 * Single source of truth for a task's rendered content.
 *
 * - Fetches the authoritative `/trajectory` once (React Query).
 * - While the task is active, an SSE stream nudges a throttled refetch on every
 *   new event so the live view stays current, then a final refetch on `done`.
 * - When terminal, the result is cached forever (refresh shows identical
 *   content — same builder, same events).
 */
export function useTrajectory(
  taskId: string | null,
  sessionStatus: TaskStatus | undefined,
): Result {
  const isActive = !!sessionStatus && ACTIVE.includes(sessionStatus);

  const query = useQuery({
    queryKey: ['trajectory', taskId],
    queryFn: () => getTrajectory(taskId as string),
    enabled: !!taskId,
    staleTime: isActive ? 0 : Infinity,
    refetchOnWindowFocus: false,
  });

  // Trailing throttle: batch event bursts into at most one refetch per 250ms.
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const refetchRef = useRef(query.refetch);
  refetchRef.current = query.refetch;

  const onActivity = useCallback(() => {
    if (timer.current) return;
    timer.current = setTimeout(() => {
      timer.current = null;
      refetchRef.current();
    }, 250);
  }, []);

  useEffect(() => () => {
    if (timer.current) clearTimeout(timer.current);
  }, []);

  useEventStream({
    taskId,
    enabled: !!taskId && isActive,
    onActivity,
    onDone: () => refetchRef.current(),
  });

  return {
    trajectory: query.data ?? null,
    isLoading: query.isLoading,
    refetch: () => query.refetch(),
  };
}

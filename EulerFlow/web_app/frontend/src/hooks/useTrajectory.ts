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
 * - Cache terminal results by execution directory so a resumed task cannot
 *   display a previous attempt's final answer.
 */
export function useTrajectory(
  taskId: string | null,
  sessionStatus: TaskStatus | undefined,
  logPath?: string | null,
): Result {
  const isActive = !!sessionStatus && ACTIVE.includes(sessionStatus);

  const query = useQuery({
    queryKey: ['trajectory', taskId, sessionStatus, logPath],
    queryFn: () => getTrajectory(taskId as string),
    enabled: !!taskId && !!sessionStatus,
    refetchInterval: isActive ? 15000 : false,
    staleTime: isActive || sessionStatus === 'paused' ? 0 : Infinity,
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
      refetchRef.current({ cancelRefetch: false });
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

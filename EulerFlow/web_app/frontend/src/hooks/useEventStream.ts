import { useEffect, useRef } from 'react';
import { openEventStream } from '../api/trajectory';
import { useQueryClient } from '@tanstack/react-query';
import type { TraceEvent } from '../types/trajectory';

interface Options {
  taskId: string | null;
  enabled: boolean;
  /** Called on any new event or status change — caller refetches the trajectory. */
  onActivity: () => void;
  onStatus?: (status: string) => void;
  onDone?: () => void;
}

/**
 * Manage an SSE EventSource over a task's event stream while `enabled`.
 *
 * Since the trajectory is always rebuilt server-side from the authoritative
 * event stream, every signal here just nudges the caller to refetch (idempotent
 * — duplicate/replayed frames are harmless). On hard failure it falls back to
 * light polling so the live view never stalls.
 */
export function useEventStream({ taskId, enabled, onActivity, onStatus, onDone }: Options): void {
  const cb = useRef({ onActivity, onStatus, onDone });
  const client = useQueryClient();
  cb.current = { onActivity, onStatus, onDone };

  useEffect(() => {
    if (!taskId || !enabled) return;

    let closed = false;
    let since = 0;
    let pollTimer: ReturnType<typeof setInterval> | null = null;

    let lastArchive = '';
    const es = openEventStream(taskId, since, {
      onUpdate: revision => {
        const key = revision.run + ':' + revision.artifacts;
        if (key !== lastArchive) {
          lastArchive = key;
          client.invalidateQueries({ queryKey: ['artifacts', taskId] });
        }
        cb.current.onActivity();
      },
      onEvent: (ev: TraceEvent) => {
        if (typeof ev.seq === 'number' && ev.seq > since) since = ev.seq;
        cb.current.onActivity();
      },
      onStatus: (s) => {
        cb.current.onStatus?.(s);
        cb.current.onActivity();
      },
      onDone: () => {
        cb.current.onDone?.();
      },
      onError: () => {
        // Native EventSource auto-reconnects; if it never recovers, polling
        // keeps the view fresh until the task reaches a terminal state.
        if (!pollTimer && !closed) {
          pollTimer = setInterval(() => cb.current.onActivity(), 2500);
        }
      },
    });

    return () => {
      closed = true;
      es.close();
      if (pollTimer) clearInterval(pollTimer);
    };
  }, [taskId, enabled, client]);
}

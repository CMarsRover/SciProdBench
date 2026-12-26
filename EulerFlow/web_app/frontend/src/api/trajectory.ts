import { apiClient } from './client';
import type { Trajectory, TraceEvent } from '../types/trajectory';

export async function getTrajectory(taskId: string): Promise<Trajectory> {
  const response = await apiClient.get<Trajectory>(`/api/tasks/${taskId}/trajectory`);
  return response.data;
}

export interface BillingResponse {
  available: boolean;
  summary: string;
}

export async function getTaskBilling(taskId: string): Promise<BillingResponse> {
  const response = await apiClient.get<BillingResponse>(`/api/tasks/${taskId}/billing`);
  return response.data;
}

export interface EventStreamHandlers {
  onUpdate?: (revision: { artifacts?: string; run?: string; retry?: string }) => void;
  onEvent?: (event: TraceEvent) => void;
  onStatus?: (status: string) => void;
  onDone?: (info: { last_seq: number }) => void;
  onError?: () => void;
}

/**
 * Open an SSE stream of canonical events with seq > `since`. The server pushes
 * `event` / `status` / `done` lines; `done` closes the stream. Returns the
 * EventSource so the caller can close it on unmount.
 */
export function openEventStream(
  taskId: string,
  since: number,
  handlers: EventStreamHandlers,
): EventSource {
  const url = `/api/tasks/${taskId}/events?since=${since}`;
  const es = new EventSource(url);
  es.addEventListener('update', (e) => handlers.onUpdate?.(JSON.parse((e as MessageEvent).data).revision));

  es.addEventListener('event', (e) => {
    try {
      handlers.onEvent?.(JSON.parse((e as MessageEvent).data));
    } catch {
      /* ignore malformed frame */
    }
  });
  es.addEventListener('status', (e) => {
    try {
      handlers.onStatus?.(JSON.parse((e as MessageEvent).data).status);
    } catch {
      /* ignore */
    }
  });
  es.addEventListener('done', (e) => {
    try {
      handlers.onDone?.(JSON.parse((e as MessageEvent).data));
    } catch {
      handlers.onDone?.({ last_seq: since });
    }
    es.close();
  });
  es.onerror = () => {
    handlers.onError?.();
  };

  return es;
}

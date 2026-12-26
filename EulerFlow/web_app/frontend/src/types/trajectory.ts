// Authoritative trajectory tree — mirrors web_app/models/trajectory.py.
// Built once on the server from the event stream and shared by the live (SSE),
// refresh and export paths, so all three render identically.

export interface TextBlock {
  type: 'text';
  text: string;
}

export interface ThinkingBlock {
  type: 'thinking';
  thinking: string;
}

export interface ToolUseBlock {
  type: 'tool_use';
  id?: string | null;
  name: string;
  input: Record<string, unknown>;
}

export interface ToolResultBlock {
  type: 'tool_result';
  tool_use_id?: string | null;
  content: unknown;
  is_error: boolean;
}

export type Block = TextBlock | ThinkingBlock | ToolUseBlock | ToolResultBlock;

export type RunStatus = 'done' | 'truncated' | 'running';

export interface WorkerRun {
  worker_name: string;
  run_index: number;
  status: RunStatus;
  started_at?: string | null;
  completed_at?: string | null;
  subtask?: string | null;
  blocks: Block[];
  sub_plan_ids: string[];
}

export interface TurnNode {
  index: number;
  agent: string;
  blocks: Block[];
  worker_runs: WorkerRun[];
}

export interface ContextMessage {
  role: string;
  blocks: Block[];
}

export interface LiveContext {
  agent: string;
  run_index: number;
  status: RunStatus;
  messages: ContextMessage[];
  char_count: number;
  token_estimate: number;
  is_active: boolean;
}

// Reuse PlanItem shape from task types.
import type { PlanItem } from './task';

export interface Trajectory {
  task_id: string;
  status: string;
  current_turn: number;
  step_count: number;
  final_answer?: string | null;
  summary?: string | null;
  error?: string | null;
  turns: TurnNode[];
  plan: PlanItem[];
  contexts: LiveContext[];
  context_tokens: number;
  truncated: boolean;
  last_seq: number;
  last_event_at?: string | null;
  worker_retries?: number;
  checkpoint_failed?: boolean;
  run_id?: string;
}

// One entry of the canonical event stream (SSE payload).
export interface TraceEvent {
  seq: number;
  ts?: string;
  span_id?: string | null;
  parent_span_id?: string | null;
  agent?: string | null;
  run_index?: number | null;
  kind: string;
  phase?: string | null;
  payload?: Record<string, unknown>;
}

export interface WorkerSelection {
  workerName: string;
  runIndex: number;
}

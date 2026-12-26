export type TaskStatus = 'pending' | 'running' | 'completed' | 'failed' | 'cancelled' | 'paused';

export interface FileInfo {
  file_id: string;
  file_name: string;
  file_type: string;
  absolute_file_path: string;
}

export interface Task {
  id: string;
  task_description: string;
  config_path: string;
  status: TaskStatus;
  created_at: string;
  updated_at: string;
  current_turn: number;
  has_checkpoint?: boolean;
  max_turns: number;
  step_count: number;
  final_answer: string | null;
  summary: string | null;
  error_message: string | null;
  file_info: FileInfo | null;
  log_path: string | null;
}

export interface TaskCreate {
  task_description: string;
  config_path: string;
  file_id?: string;
}

export interface Message {
  role: string;
  content: string;
  agent_name?: string;
}

export interface TaskStatusUpdate {
  id: string;
  status: TaskStatus;
  current_turn: number;
  step_count: number;
  recent_logs: unknown[];
  messages: Message[];
  final_answer: string | null;
  summary: string | null;
  error_message: string | null;
}

export interface TaskListResponse {
  tasks: Task[];
  total: number;
  page: number;
  page_size: number;
}

export interface ConfigListResponse {
  configs: string[];
  default: string;
}

export interface PlanItem {
  id: string;
  description: string;
  status: 'pending' | 'in_progress' | 'done' | 'cancelled';
  notes?: string;
  parent_id?: string;
}

export interface PlanResponse {
  items: PlanItem[];
}

export interface UploadResponse {
  file_id: string;
  file_name: string;
  file_type: string;
  absolute_file_path: string;
}

// Tracer log structures (returned by GET /api/tasks/{id}/logs)
export interface StepLog {
  seq: number;
  ts: string;
  type: string;
  [key: string]: unknown;
}

export interface AgentStateEntry {
  updated_at: string;
  state: {
    message_history?: Array<{ role: string; content: unknown }>;
    [key: string]: unknown;
  };
}

export interface TaskLogMeta {
  task_id: string;
  attempt_id: number;
  retry_id: number;
  task_description: string;
  status: string;
  start_time?: string;
  end_time?: string;
  final_boxed_answer?: string;
  error?: string;
  [key: string]: unknown;
}

export interface TaskLogData {
  task_meta: TaskLogMeta;
  agent_states: Record<string, AgentStateEntry>;
  step_logs: StepLog[];
}

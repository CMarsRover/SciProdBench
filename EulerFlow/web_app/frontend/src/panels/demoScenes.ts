import type { Trajectory, WorkerSelection } from '../types/trajectory';

export interface Scene {
  id: 'trace' | 'map' | 'plan' | 'worker' | 'sandbox' | 'context' | 'end';
  label: string;
  selection?: WorkerSelection;
}

export function scenes(t: Trajectory): Scene[] {
  const list: Scene[] = [{ id: 'trace', label: '研究轨迹' }, { id: 'map', label: '任务分工图' }];
  if (t.plan.length) list.push({ id: 'plan', label: '研究计划' });
  // Keep the newest invocation of each role so a busy worker cannot starve other views.
  const workers = new Map<string, Scene>();
  for (const turn of t.turns) {
    for (const run of turn.worker_runs) {
      workers.set(run.worker_name, {
        id: 'worker', label: run.worker_name + '-' + (run.run_index + 1),
        selection: { workerName: run.worker_name, runIndex: run.run_index },
      });
    }
  }
  list.push(...workers.values(), { id: 'sandbox', label: '计算沙箱' });
  if (t.contexts.length) list.push({ id: 'context', label: '上下文窗口' });
  if (t.status !== 'running' && t.status !== 'pending') {
    const labels: Record<string, string> = { completed: '最终报告', failed: '运行失败', paused: '任务暂停', cancelled: '任务取消' };
    list.push({ id: 'end', label: labels[t.status] ?? '任务状态' });
  }
  return list;
}

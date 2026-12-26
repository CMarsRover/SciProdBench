import { useQuery } from '@tanstack/react-query';
import { Cpu, GitBranch, Layers, Receipt } from 'lucide-react';
import { getTaskBilling } from '../api/trajectory';
import { tokenLabel } from '../utils/blocks';
import type { PanelContext } from './types';

function Stat({ icon, label, value }: { icon: React.ReactNode; label: string; value: React.ReactNode }) {
  return (
    <div className="flex items-center gap-2 rounded-lg border border-[#e0d6c8] bg-white/55 px-3 py-2">
      <div className="text-[var(--euler-sage)]">{icon}</div>
      <div className="min-w-0">
        <div className="text-[10px] uppercase tracking-wide text-[#9a948c]">{label}</div>
        <div className="text-sm font-semibold text-[var(--euler-graphite)]">{value}</div>
      </div>
    </div>
  );
}

/** Counters from the trajectory + the saved billing summary (when available). */
export default function MetricsPanel({ taskId, trajectory, isRunning }: PanelContext) {
  const { data: billing } = useQuery({
    queryKey: ['billing', taskId, trajectory?.run_id],
    queryFn: () => getTaskBilling(taskId as string),
    enabled: !!taskId && !isRunning,
    staleTime: Infinity,
  });

  const workerRuns = trajectory ? trajectory.turns.reduce((n, t) => n + t.worker_runs.length, 0) : 0;

  return (
    <div className="flex h-full flex-col">
      <div className="flex-1 space-y-3 overflow-y-auto p-3">
        <div className="grid grid-cols-2 gap-2">
          <Stat icon={<GitBranch className="h-4 w-4" />} label="Worker 请求重试" value={trajectory?.worker_retries ?? 0} />
          <Stat icon={<Layers className="h-4 w-4" />} label="轮次" value={trajectory?.current_turn ?? 0} />
          <Stat icon={<GitBranch className="h-4 w-4" />} label="步数" value={trajectory?.step_count ?? 0} />
          <Stat icon={<Cpu className="h-4 w-4" />} label="上下文 token" value={`${tokenLabel(trajectory?.context_tokens ?? 0)}`} />
          <Stat
            icon={<GitBranch className="h-4 w-4" />}
            label="Worker 运行"
            value={`${workerRuns}${trajectory?.truncated ? ' · 有截断' : ''}`}
          />
        </div>

        {billing?.available && billing.summary && (
          <div className="space-y-1">
            <div className="flex items-center gap-1.5 text-xs text-[#8a8176]">
              <Receipt className="h-3.5 w-3.5" />
              <span>计费</span>
            </div>
            <pre className="max-h-64 overflow-auto whitespace-pre-wrap rounded border border-[#ded4c6] bg-white/60 p-2 text-xs text-[#6f665d]">
              {billing.summary}
            </pre>
          </div>
        )}
      </div>
    </div>
  );
}

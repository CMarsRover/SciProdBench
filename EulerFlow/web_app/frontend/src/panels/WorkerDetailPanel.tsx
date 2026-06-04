import { Bot, MousePointerClick } from 'lucide-react';
import type { WorkerRun } from '../types/trajectory';
import { BlockList } from '../components/trajectory/BlockRenderer';
import type { PanelContext } from './types';

const STATUS_LABEL: Record<WorkerRun['status'], string> = {
  done: '完成',
  truncated: '截断',
  running: '进行中',
};

function findRun(ctx: PanelContext): WorkerRun | null {
  if (!ctx.trajectory || !ctx.selection) return null;
  for (const turn of ctx.trajectory.turns) {
    for (const run of turn.worker_runs) {
      if (run.worker_name === ctx.selection.workerName && run.run_index === ctx.selection.runIndex) {
        return run;
      }
    }
  }
  return null;
}

/** Full transcript of the worker run selected via a WorkerRunCard. */
export default function WorkerDetailPanel(ctx: PanelContext) {
  const run = findRun(ctx);

  if (!run) {
    return (
      <div className="flex h-full flex-col items-center justify-center gap-2 p-6 text-center text-sm text-[#8a8176]">
        <MousePointerClick className="h-5 w-5" />
        <span>点击轨迹中的 Worker 卡片查看其完整运行</span>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center gap-2 border-b border-[#ded4c6] px-4 py-2">
        <Bot className="h-4 w-4 text-[var(--euler-copper)]" />
        <span className="truncate text-sm font-semibold text-[var(--euler-graphite)]">{run.worker_name}</span>
        <span className="text-xs text-[#aaa196]">#{run.run_index}</span>
        <span className="ml-auto rounded-full bg-[#eee8dc] px-2 py-0.5 text-xs text-[#7d746a]">
          {STATUS_LABEL[run.status]}
        </span>
      </div>
      <div className="flex-1 space-y-3 overflow-y-auto p-3">
        {run.subtask && (
          <div className="rounded-lg border border-[#e0d6c8] bg-white/55 px-3 py-2 text-xs text-[#6f665d]">
            <span className="font-medium text-[var(--euler-graphite)]">子任务：</span>
            {run.subtask}
          </div>
        )}
        {run.blocks.length > 0 ? (
          <BlockList blocks={run.blocks} />
        ) : (
          <p className="text-sm text-[#8a8176]">该运行暂无可显示内容</p>
        )}
      </div>
    </div>
  );
}

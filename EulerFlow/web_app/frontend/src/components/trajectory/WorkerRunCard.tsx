import { Bot, ChevronRight, Loader2 } from 'lucide-react';
import type { WorkerRun } from '../../types/trajectory';

const STATUS_BADGE: Record<WorkerRun['status'], { label: string; cls: string }> = {
  done: { label: '完成', cls: 'bg-[#e4ece7] text-[var(--euler-sage)]' },
  truncated: { label: '截断', cls: 'bg-[#fbe7d8] text-[var(--euler-copper)]' },
  running: { label: '进行中', cls: 'bg-[#e6edf0] text-[var(--euler-blue)]' },
};

/** A compact, clickable card for one worker run — drills into WorkerDetailPanel. */
export default function WorkerRunCard({ run, onOpen }: { run: WorkerRun; onOpen: () => void }) {
  const badge = STATUS_BADGE[run.status];
  return (
    <button
      onClick={onOpen}
      className="flex w-full items-center gap-2 rounded-lg border border-[#e0d6c8] bg-[#fbf7ef]/80 px-3 py-2 text-left transition-colors hover:border-[var(--euler-copper)] hover:bg-white"
    >
      <div className="flex h-7 w-7 flex-shrink-0 items-center justify-center rounded-full bg-[#eee8dc]">
        {run.status === 'running' ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--euler-copper)]" />
        ) : (
          <Bot className="h-3.5 w-3.5 text-[var(--euler-copper)]" />
        )}
      </div>
      <div className="min-w-0 flex-1">
        <div className="flex items-center gap-2">
          <span className="truncate text-sm font-medium text-[var(--euler-graphite)]">{run.worker_name}</span>
          <span className="text-xs text-[#aaa196]">#{run.run_index}</span>
          <span className={`rounded-full px-1.5 py-0.5 text-[10px] ${badge.cls}`}>{badge.label}</span>
        </div>
        {run.subtask && <p className="mt-0.5 truncate text-xs text-[#8a8176]">{run.subtask}</p>}
      </div>
      <ChevronRight className="h-4 w-4 flex-shrink-0 text-[#b8afa5]" />
    </button>
  );
}

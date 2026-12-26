import { Loader2, Plus, Trash2 } from 'lucide-react';
import type { Task } from '../../types/task';

interface SidebarProps {
  tasks: Task[];
  selectedTaskId: string | null;
  isAnyTaskRunning: boolean;
  onSelect: (id: string) => void;
  onNew: () => void;
  onDelete: (task: Task) => void;
}

/** Left column: logo, new-research button, task history list. */
export default function Sidebar({ tasks, selectedTaskId, isAnyTaskRunning, onSelect, onNew, onDelete }: SidebarProps) {
  return (
    <div className="flex h-full flex-col p-3">
      <div className="mb-3 flex items-center gap-3 px-2 py-2">
        <img
          src="/north_star_researcher_logo.svg"
          alt="欧拉"
          className="h-9 w-9 rounded-xl shadow-[0_10px_30px_rgba(39,35,31,0.08)]"
        />
        <div className="min-w-0">
          <div className="text-sm font-semibold tracking-wide text-[var(--euler-ink)]">欧拉</div>
          <div className="text-xs text-[#7d746a]">EulerFlow</div>
        </div>
      </div>

      <button
        onClick={onNew}
        disabled={isAnyTaskRunning}
        className={`mb-3 flex w-full items-center gap-3 rounded-lg border px-3 py-2.5 text-sm transition-colors ${
          isAnyTaskRunning
            ? 'cursor-not-allowed border-[#e3dbd0] bg-[#eee8dc] text-[#aaa196]'
            : 'border-[#d8d0c4] bg-white/70 text-[var(--euler-graphite)] hover:border-[var(--euler-sage)] hover:bg-white'
        }`}
      >
        <Plus className="w-4 h-4" />
        <span>新建研究</span>
      </button>

      <div className="flex-1 space-y-1 overflow-y-auto">
        {tasks.map((task) => (
          <div
            key={task.id}
            className={`group flex cursor-pointer items-center gap-2 rounded-lg p-3 transition-colors ${
              selectedTaskId === task.id ? 'border border-[#c9bca8] bg-[#efe7d9]' : 'hover:bg-white/65'
            }`}
            onClick={() => onSelect(task.id)}
          >
            <div className="min-w-0 flex-1 line-clamp-2 break-all text-sm leading-snug text-[var(--euler-graphite)]">
              {task.task_description}
            </div>
            {(task.status === 'running' || task.status === 'pending') && (
              <Loader2 className="h-3 w-3 animate-spin text-[var(--euler-copper)]" />
            )}
            {task.status === 'paused' && <span className="text-xs font-medium text-[var(--euler-copper)]">暂停</span>}
            <button
              onClick={(e) => {
                e.stopPropagation();
                onDelete(task);
              }}
              title="删除研究"
              aria-label={`删除研究：${task.task_description.slice(0, 32)}`}
              className="shrink-0 rounded p-2 text-stone-500 hover:bg-red-50 hover:text-red-600"
            >
              <Trash2 className="w-4 h-4" />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}

import { useState } from 'react';
import { CheckCircle2, Circle, Loader2, MinusCircle, ChevronDown, ChevronUp, ClipboardList } from 'lucide-react';
import type { PlanItem } from '../../types/task';

interface PlanPanelProps {
  items: PlanItem[];
}

export default function PlanPanel({ items }: PlanPanelProps) {
  const topLevel = items.filter((i) => !i.parent_id);
  const byParent = items.reduce<Record<string, PlanItem[]>>((acc, item) => {
    if (item.parent_id) {
      acc[item.parent_id] = acc[item.parent_id] ?? [];
      acc[item.parent_id].push(item);
    }
    return acc;
  }, {});

  const doneCount = items.filter((i) => i.status === 'done').length;
  const runningCount = items.filter((i) => i.status === 'in_progress').length;
  const pendingCount = items.filter((i) => i.status === 'pending').length;

  return (
    <div className="flex flex-col h-full">
      {/* Sidebar header */}
      <div className="sticky top-0 z-10 flex items-center gap-2 border-b border-[#ded4c6] bg-[#fbf7ef]/95 px-4 py-3">
        <ClipboardList className="h-4 w-4 flex-shrink-0 text-[var(--euler-sage)]" />
        <span className="text-sm font-semibold text-[var(--euler-graphite)]">研究计划</span>
      </div>

      {/* Progress counters — only when there are items */}
      {items.length > 0 && (
        <div className="flex items-center gap-1.5 border-b border-[#eee3d5] px-4 py-2">
          {doneCount > 0 && (
            <span className="rounded-full bg-[#e4ece7] px-1.5 py-0.5 text-xs text-[var(--euler-sage)]">
              {doneCount} 完成
            </span>
          )}
          {runningCount > 0 && (
            <span className="rounded-full bg-[#e6edf0] px-1.5 py-0.5 text-xs text-[var(--euler-blue)]">
              {runningCount} 进行中
            </span>
          )}
          {pendingCount > 0 && (
            <span className="rounded-full bg-[#eee8dc] px-1.5 py-0.5 text-xs text-[#7d746a]">
              {pendingCount} 待定
            </span>
          )}
        </div>
      )}

      {/* Plan items */}
      <div className="flex-1 overflow-y-auto divide-y divide-[#f0e7dc] py-1">
        {items.length === 0 ? (
          <div className="flex items-center gap-2 px-4 py-4 text-xs text-[#8a8176]">
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
            <span>等待计划生成...</span>
          </div>
        ) : (
          topLevel.map((item) => (
            <PlanItemRow
              key={item.id}
              item={item}
              children={byParent[item.id] ?? []}
              grandchildren={byParent}
            />
          ))
        )}
      </div>
    </div>
  );
}

interface PlanItemRowProps {
  item: PlanItem;
  children: PlanItem[];
  grandchildren: Record<string, PlanItem[]>;
  depth?: number;
}

function PlanItemRow({ item, children, grandchildren, depth = 0 }: PlanItemRowProps) {
  const [expanded, setExpanded] = useState(false);
  const hasNotes = Boolean(item.notes);
  const hasChildren = children.length > 0;
  const isClickable = hasNotes || hasChildren;

  const pl = depth === 0 ? 'pl-4' : depth === 1 ? 'pl-7' : 'pl-10';

  return (
    <div>
      <button
        onClick={() => isClickable && setExpanded(!expanded)}
        className={`w-full flex items-start gap-2 py-2 pr-3 text-left ${pl} ${
          isClickable ? 'cursor-pointer hover:bg-[#f4ede3]' : 'cursor-default'
        } ${item.status === 'cancelled' ? 'opacity-40' : ''}`}
      >
        <div className="mt-0.5 flex-shrink-0">
          <StatusIcon status={item.status} />
        </div>

        <div className="flex-1 min-w-0">
          <span
            className={`block text-xs leading-snug text-[var(--euler-graphite)] ${
              item.status === 'cancelled' ? 'text-[#aaa196] line-through' : ''
            } ${item.status === 'in_progress' ? 'font-medium text-[var(--euler-blue)]' : ''}`}
          >
            {item.description}
          </span>

          {expanded && hasNotes && (
            <p className="mt-1 text-xs leading-relaxed text-[#8a8176]">{item.notes}</p>
          )}
        </div>

        {isClickable && (
          <div className="mt-0.5 flex-shrink-0">
            {expanded ? (
              <ChevronUp className="w-3 h-3 text-[#b8afa5]" />
            ) : (
              <ChevronDown className="w-3 h-3 text-[#b8afa5]" />
            )}
          </div>
        )}
      </button>

      {expanded && hasChildren && (
        <div className="ml-6 border-l border-[#ded4c6]">
          {children.map((child) => (
            <PlanItemRow
              key={child.id}
              item={child}
              children={grandchildren[child.id] ?? []}
              grandchildren={grandchildren}
              depth={depth + 1}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function StatusIcon({ status }: { status: PlanItem['status'] }) {
  switch (status) {
    case 'done':
      return <CheckCircle2 className="h-3.5 w-3.5 text-[var(--euler-sage)]" />;
    case 'in_progress':
      return <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--euler-blue)]" />;
    case 'cancelled':
      return <MinusCircle className="h-3.5 w-3.5 text-[#b8afa5]" />;
    default:
      return <Circle className="h-3.5 w-3.5 text-[#b8afa5]" />;
  }
}

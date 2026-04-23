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
      <div className="flex items-center gap-2 px-4 py-3 border-b border-gray-100 bg-gray-50 sticky top-0 z-10">
        <ClipboardList className="w-4 h-4 text-gray-500 flex-shrink-0" />
        <span className="text-sm font-semibold text-gray-700">Research Plan</span>
      </div>

      {/* Progress counters — only when there are items */}
      {items.length > 0 && (
        <div className="flex items-center gap-1.5 px-4 py-2 border-b border-gray-100">
          {doneCount > 0 && (
            <span className="text-xs px-1.5 py-0.5 rounded-full bg-green-100 text-green-700">
              {doneCount} done
            </span>
          )}
          {runningCount > 0 && (
            <span className="text-xs px-1.5 py-0.5 rounded-full bg-blue-100 text-blue-700">
              {runningCount} active
            </span>
          )}
          {pendingCount > 0 && (
            <span className="text-xs px-1.5 py-0.5 rounded-full bg-gray-100 text-gray-500">
              {pendingCount} pending
            </span>
          )}
        </div>
      )}

      {/* Plan items */}
      <div className="flex-1 overflow-y-auto divide-y divide-gray-50 py-1">
        {items.length === 0 ? (
          <div className="flex items-center gap-2 px-4 py-4 text-xs text-gray-400">
            <Loader2 className="w-3.5 h-3.5 animate-spin" />
            <span>Waiting for plan...</span>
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
          isClickable ? 'hover:bg-gray-50 cursor-pointer' : 'cursor-default'
        } ${item.status === 'cancelled' ? 'opacity-40' : ''}`}
      >
        <div className="mt-0.5 flex-shrink-0">
          <StatusIcon status={item.status} />
        </div>

        <div className="flex-1 min-w-0">
          <span
            className={`text-xs text-gray-800 leading-snug block ${
              item.status === 'cancelled' ? 'line-through text-gray-400' : ''
            } ${item.status === 'in_progress' ? 'font-medium text-blue-700' : ''}`}
          >
            {item.description}
          </span>

          {expanded && hasNotes && (
            <p className="mt-1 text-xs text-gray-400 leading-relaxed">{item.notes}</p>
          )}
        </div>

        {isClickable && (
          <div className="mt-0.5 flex-shrink-0">
            {expanded ? (
              <ChevronUp className="w-3 h-3 text-gray-300" />
            ) : (
              <ChevronDown className="w-3 h-3 text-gray-300" />
            )}
          </div>
        )}
      </button>

      {expanded && hasChildren && (
        <div className="border-l border-gray-200 ml-6">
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
      return <CheckCircle2 className="w-3.5 h-3.5 text-green-500" />;
    case 'in_progress':
      return <Loader2 className="w-3.5 h-3.5 text-blue-500 animate-spin" />;
    case 'cancelled':
      return <MinusCircle className="w-3.5 h-3.5 text-gray-300" />;
    default:
      return <Circle className="w-3.5 h-3.5 text-gray-300" />;
  }
}


import { useState } from 'react';
import { CheckCircle, ChevronDown, ChevronRight, List } from 'lucide-react';
import type { Trajectory, WorkerSelection } from '../../types/trajectory';
import { stripThink } from '../../utils/blocks';
import MarkdownRenderer from '../common/MarkdownRenderer';
import TrajectoryView from '../trajectory/TrajectoryView';

/**
 * Completed view = collapsible reasoning trajectory (the SAME TrajectoryView as
 * live, so history ≡ live) + the final answer / summary.
 */
export default function CompletedView({
  trajectory,
  onOpenWorker,
}: {
  trajectory: Trajectory;
  onOpenWorker: (sel: WorkerSelection) => void;
}) {
  const [expanded, setExpanded] = useState(false);

  const finalAnswer = stripThink(trajectory.final_answer || '');
  const summary = stripThink(trajectory.summary || '');
  const showFinal = finalAnswer && finalAnswer !== summary;
  const hasTrajectory = trajectory.turns.length > 0;

  return (
    <>
      {hasTrajectory && (
        <div>
          <button
            onClick={() => setExpanded((e) => !e)}
            className="flex w-full items-center justify-center gap-2 px-4 py-2 text-sm font-medium text-[#7d746a] transition-colors hover:text-[var(--euler-ink)]"
          >
            <List className="w-4 h-4" />
            <span>{expanded ? '收起' : '展开'}推理轨迹</span>
            {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          </button>
          {expanded && (
            <div className="pt-4">
              <TrajectoryView trajectory={trajectory} onOpenWorker={onOpenWorker} />
            </div>
          )}
        </div>
      )}

      <div className="flex items-center justify-center gap-2 rounded-lg border border-[#c7d4cb] bg-[#eef4ef] py-2 text-sm font-medium text-[var(--euler-sage)]">
        <CheckCircle className="w-4 h-4" />
        <span>研究结论</span>
      </div>

      {showFinal && (
        <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
          <MarkdownRenderer content={finalAnswer} />
        </div>
      )}
      {summary && (
        <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
          <MarkdownRenderer content={summary} />
        </div>
      )}
    </>
  );
}

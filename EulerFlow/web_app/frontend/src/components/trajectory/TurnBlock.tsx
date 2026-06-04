import type { TurnNode, WorkerSelection } from '../../types/trajectory';
import { BlockList } from './BlockRenderer';
import WorkerRunCard from './WorkerRunCard';

/** One main-agent turn: its blocks plus any worker runs it spawned. */
export default function TurnBlock({
  turn,
  thinkingExpanded,
  onOpenWorker,
}: {
  turn: TurnNode;
  thinkingExpanded?: boolean;
  onOpenWorker: (sel: WorkerSelection) => void;
}) {
  const hasBlocks = turn.blocks.length > 0;
  const hasWorkers = turn.worker_runs.length > 0;
  if (!hasBlocks && !hasWorkers) return null;

  return (
    <div className="flex items-start gap-4">
      <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-white shadow-[0_10px_30px_rgba(39,35,31,0.08)]">
        <img src="/north_star_researcher_logo.svg" alt="欧拉" className="h-8 w-8 rounded-full" />
      </div>
      <div className="min-w-0 flex-1 space-y-3">
        {hasBlocks && <BlockList blocks={turn.blocks} thinkingExpanded={thinkingExpanded} />}
        {hasWorkers && (
          <div className="space-y-2">
            {turn.worker_runs.map((run) => (
              <WorkerRunCard
                key={`${run.worker_name}-${run.run_index}`}
                run={run}
                onOpen={() => onOpenWorker({ workerName: run.worker_name, runIndex: run.run_index })}
              />
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

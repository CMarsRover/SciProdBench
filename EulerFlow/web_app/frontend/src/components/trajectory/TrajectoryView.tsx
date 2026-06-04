import type { Trajectory, WorkerSelection } from '../../types/trajectory';
import TurnBlock from './TurnBlock';

/**
 * Render the turn sequence of a trajectory. Used identically for live, refresh
 * and the collapsed completed view — the single render path.
 */
export default function TrajectoryView({
  trajectory,
  thinkingExpanded,
  onOpenWorker,
}: {
  trajectory: Trajectory;
  thinkingExpanded?: boolean;
  onOpenWorker: (sel: WorkerSelection) => void;
}) {
  return (
    <div className="space-y-6">
      {trajectory.turns.map((turn) => (
        <TurnBlock
          key={turn.index}
          turn={turn}
          thinkingExpanded={thinkingExpanded}
          onOpenWorker={onOpenWorker}
        />
      ))}
    </div>
  );
}

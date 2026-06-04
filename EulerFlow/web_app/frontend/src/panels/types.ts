import type { ReactNode } from 'react';
import type { LucideIcon } from 'lucide-react';
import type { Trajectory, WorkerSelection } from '../types/trajectory';
import type { TaskStatus } from '../types/task';

export type Dock = 'left' | 'right' | 'bottom';

/** Everything a panel needs to render — built once per render in App. */
export interface PanelContext {
  taskId: string | null;
  trajectory: Trajectory | null;
  status: TaskStatus | undefined;
  isRunning: boolean;
  selection: WorkerSelection | null;
  setSelection: (sel: WorkerSelection | null) => void;
  openPanel: (id: string) => void;
}

/**
 * A registered panel. Adding a panel = one entry here + its component; the
 * Header toggle and dock placement are derived automatically (zero scaffold
 * changes). `badge` renders a live value on the Header toggle even while the
 * panel is closed (e.g. Context shows the LLM token total).
 */
export interface PanelDef {
  id: string;
  title: string;
  icon: LucideIcon;
  dock: Dock;
  defaultOpen?: boolean;
  order?: number;
  status?: 'ready' | 'reserved';
  badge?: (ctx: PanelContext) => string | number | null;
  render: (ctx: PanelContext) => ReactNode;
}

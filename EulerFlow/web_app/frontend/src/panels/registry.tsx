import { Activity, Bot, Boxes, ClipboardList } from 'lucide-react';
import PlanPanel from '../components/task/PlanPanel';
import MetricsPanel from './MetricsPanel';
import WorkerDetailPanel from './WorkerDetailPanel';
import SandboxPanel from './SandboxPanel';
import type { PanelDef } from './types';

export type { PanelDef, PanelContext, Dock } from './types';

/**
 * The single extension point for panels. Add a panel = one entry here + its
 * component. The Header toggle, badge and dock placement follow automatically.
 */
export const PANELS: PanelDef[] = [
  {
    id: 'sandbox', title: '计算沙箱', icon: Boxes, dock: 'bottom', order: 1,
    status: 'ready', render: (ctx) => <SandboxPanel {...ctx} />,
  },
  {
    id: 'plan',
    title: '研究计划',
    icon: ClipboardList,
    dock: 'right',
    order: 1,
    status: 'ready',
    defaultOpen: true,
    render: (ctx) => <PlanPanel items={ctx.trajectory?.plan ?? []} />,
  },
  {
    id: 'metrics',
    title: '指标',
    icon: Activity,
    dock: 'right',
    order: 2,
    status: 'ready',
    render: (ctx) => <MetricsPanel {...ctx} />,
  },
  {
    id: 'worker',
    title: 'Worker 详情',
    icon: Bot,
    dock: 'right',
    order: 3,
    status: 'ready',
    render: (ctx) => <WorkerDetailPanel {...ctx} />,
  },
];

export function panelsForDock(dock: PanelDef['dock']): PanelDef[] {
  return PANELS.filter((p) => p.dock === dock).sort((a, b) => (a.order ?? 99) - (b.order ?? 99));
}

export const DEFAULT_OPEN = PANELS.filter((p) => p.defaultOpen).map((p) => p.id);

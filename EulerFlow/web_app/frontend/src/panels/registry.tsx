import { Activity, Bot, Boxes, Bug, ClipboardList, Cpu } from 'lucide-react';
import PlanPanel from '../components/task/PlanPanel';
import DebugPanel from '../components/task/DebugPanel';
import ContextPanel from './ContextPanel';
import MetricsPanel from './MetricsPanel';
import WorkerDetailPanel from './WorkerDetailPanel';
import SandboxPanel from './SandboxPanel';
import { tokenLabel } from '../utils/blocks';
import type { PanelDef } from './types';

export type { PanelDef, PanelContext, Dock } from './types';

/**
 * The single extension point for panels. Add a panel = one entry here + its
 * component. The Header toggle, badge and dock placement follow automatically.
 */
export const PANELS: PanelDef[] = [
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
  {
    id: 'context',
    title: '上下文窗口',
    icon: Cpu,
    dock: 'bottom',
    order: 1,
    status: 'ready',
    badge: (ctx) => (ctx.trajectory && ctx.trajectory.context_tokens ? `${tokenLabel(ctx.trajectory.context_tokens)} tok` : null),
    render: (ctx) => <ContextPanel {...ctx} />,
  },
  {
    id: 'debug',
    title: 'Debug 日志',
    icon: Bug,
    dock: 'bottom',
    order: 2,
    status: 'ready',
    render: (ctx) =>
      ctx.taskId ? <DebugPanel taskId={ctx.taskId} isRunning={ctx.isRunning} inline /> : null,
  },
  {
    id: 'sandbox',
    title: '计算沙箱',
    icon: Boxes,
    dock: 'bottom',
    order: 3,
    status: 'ready',
    render: (ctx) => <SandboxPanel key={ctx.taskId} {...ctx} />,
  },
];

export function panelsForDock(dock: PanelDef['dock']): PanelDef[] {
  return PANELS.filter((p) => p.dock === dock).sort((a, b) => (a.order ?? 99) - (b.order ?? 99));
}

export const DEFAULT_OPEN = PANELS.filter((p) => p.defaultOpen).map((p) => p.id);

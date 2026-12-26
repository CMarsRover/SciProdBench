import { useState, type ReactNode } from 'react';
import { Bot, ChevronDown, ChevronRight, Maximize2, Minimize2, Minus, Plus } from 'lucide-react';
import type { PanelContext } from './types';
import type { ToolUseBlock, WorkerRun } from '../types/trajectory';
import type { PlanItem } from '../types/task';
import './assignments.css';

const labels: Record<string, string> = {
  pending: '待执行', running: '运行中', in_progress: '进行中', done: '完成',
  completed: '完成', cancelled: '已取消', truncated: '中断', failed: '失败', paused: '暂停',
};

function Branch({ title, detail, status, children, onOpen }: {
  title: string; detail?: string; status: string; children?: ReactNode; onOpen?: () => void;
}) {
  const [closed, setClosed] = useState(false);
  const [expanded, setExpanded] = useState(false);
  return <li>
    <div className="assignment-node" data-state={status}>
      <div className="flex items-center gap-2">
        {onOpen ? <button className="flex items-center gap-1 font-semibold hover:underline" onClick={onOpen} title="查看 Worker 详情">
          <Bot size={15} />{title}</button> : <strong>{title}</strong>}
        <span className="ml-auto whitespace-nowrap">{labels[status] ?? status}</span>
        {children && <button onClick={() => setClosed(!closed)} aria-expanded={!closed} title={closed ? '展开分支' : '折叠分支'}>
          {closed ? <ChevronRight size={15} /> : <ChevronDown size={15} />}
        </button>}
      </div>
      {detail && <button title={expanded ? '收起任务' : '展开任务'} onClick={() => setExpanded(!expanded)}
        className={`mt-1 block w-full break-words text-left leading-5 text-stone-700 ${expanded ? 'whitespace-pre-wrap' : 'line-clamp-2'}`}>{detail}</button>}
    </div>
    {!closed && children && <ul>{children}</ul>}
  </li>;
}

export default function AssignmentMap({ trajectory, status, isRunning, setSelection, openPanel }: PanelContext) {
  const [zoom, setZoom] = useState(85);
  const [large, setLarge] = useState(false);
  if (!trajectory) return <p className="p-4 text-xs">暂无任务轨迹</p>;
  const { turns, plan } = trajectory;
  const assigned = new Map<string, WorkerRun[]>();
  const unmatched: WorkerRun[] = [];
  for (const turn of turns) {
    const calls = turn.blocks.filter((b): b is ToolUseBlock => b.type === 'tool_use');
    for (const run of turn.worker_runs) {
      const candidates = calls.filter(c => c.name === run.worker_name + '__execute_subtask');
      const call = candidates.length === 1 ? candidates[0] :
        candidates.find(c => run.subtask && c.input.subtask === run.subtask);
      const id = String(call?.input.plan_item_id ?? '');
      if (id && plan.some(p => p.id === id)) assigned.set(id, [...(assigned.get(id) ?? []), run]);
      else unmatched.push(run);
    }
  }
  const worker = (run: WorkerRun, children?: ReactNode) => <Branch key={run.worker_name + ':' + run.run_index}
    title={run.worker_name + ' #' + (run.run_index + 1)} detail={run.subtask ?? undefined}
    status={!isRunning && run.status === 'running' ? 'truncated' : run.status}
    onOpen={() => {
      setSelection({ workerName: run.worker_name, runIndex: run.run_index });
      setLarge(false);
      openPanel('worker');
    }}>{children}</Branch>;
  function item(p: PlanItem): ReactNode {
    const children = plan.filter(child => child.parent_id === p.id).map(item);
    const runs = assigned.get(p.id) ?? [];
    const leaves = children.length ? children : undefined;
    return <Branch key={p.id} title={'任务 ' + p.id} status={p.status} detail={p.description}>
      {runs.length === 1 ? worker(runs[0], leaves) : runs.length ? [...runs.map(r => worker(r)), ...children] : leaves}
    </Branch>;
  }
  const branches = [...plan.filter(p => !p.parent_id || !plan.some(parent => parent.id === p.parent_id)).map(item),
    ...unmatched.map(r => worker(r))];
  return <div className={`flex flex-col bg-[#fcfbf8] text-xs ${large ? 'fixed inset-0 z-50' : 'h-full'}`}>
    <div className="flex items-center gap-3 border-b px-3 py-2">
      <span className="mr-auto">{plan.filter(p => p.status === 'done').length}/{plan.length} 项完成</span>
      <button title="缩小" onClick={() => setZoom(Math.max(50, zoom - 10))}><Minus size={15}/></button>
      <button title="恢复原始大小" onClick={() => setZoom(100)}>{zoom}%</button>
      <button title="放大" onClick={() => setZoom(Math.min(160, zoom + 10))}><Plus size={15}/></button>
      <button title={large ? '退出全屏' : '全屏'} onClick={() => setLarge(!large)}>
        {large ? <Minimize2 size={15}/> : <Maximize2 size={15}/>}
      </button>
    </div>
    <div className="flex min-h-0 flex-1 overflow-auto">
      <ul className="assignments" style={{ zoom: zoom / 100 }}>
        <Branch title={turns[0]?.agent ?? '主 Agent'} status={status ?? trajectory.status}
          detail={`第 ${trajectory.current_turn} 轮 · ${trajectory.step_count} 步`}>
          {branches.length ? branches : undefined}
        </Branch>
      </ul>
    </div>
  </div>;
}

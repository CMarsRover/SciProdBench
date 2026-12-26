import { Loader2, Menu, Share2, Square, X } from 'lucide-react';
import type { TaskStatus } from '../../types/task';
import type { PanelDef, PanelContext } from '../../panels/types';
import type { PanelLayout } from '../../hooks/usePanelLayout';
import HeaderWordmark from './Wordmark';

interface HeaderProps {
  sidebarOpen: boolean;
  onToggleSidebar: () => void;
  hasTask: boolean;
  status?: TaskStatus;
  currentTurn: number;
  stepCount: number;
  onPause: () => void;
  onStop: () => void;
  onResume: () => void;
  pausePending: boolean;
  stopPending: boolean;
  resumePending: boolean;
  hasCheckpoint?: boolean;
  panels: PanelDef[];
  layout: PanelLayout;
  panelCtx: PanelContext;
  onShare: () => void;
  sharing: boolean;
}

export default function Header(props: HeaderProps) {
  const { status, panels, layout, panelCtx } = props;
  const isActive = status === 'running' || status === 'pending';

  return (
    <header className="flex min-h-[56px] items-center gap-3 border-b border-[#ded4c6] bg-[#fbf7ef]/90 px-4 py-2 backdrop-blur">
      <button
        onClick={props.onToggleSidebar}
        className="rounded-lg p-2 text-[#6f665d] transition-colors hover:bg-[#eee8dc]"
      >
        {props.sidebarOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
      </button>
      <HeaderWordmark />

      <div className="ml-auto flex min-w-0 items-center gap-3 overflow-x-auto whitespace-nowrap text-sm">
        {isActive && (
          <>
            <div className="flex items-center gap-2 text-[var(--euler-blue)]">
              <Loader2 className="w-4 h-4 animate-spin" />
              <span>第 {props.currentTurn} 轮 · {props.stepCount} 步</span>
            </div>
            <button
              onClick={props.onPause}
              disabled={props.pausePending}
              className="flex items-center gap-1.5 rounded-lg bg-[var(--euler-copper)] px-3 py-1.5 text-white transition-colors hover:bg-[#aa5635] disabled:opacity-50"
            >
              <svg className="w-3 h-3 fill-current" viewBox="0 0 24 24"><rect x="6" y="4" width="4" height="16" /><rect x="14" y="4" width="4" height="16" /></svg>
              <span>暂停</span>
            </button>
            <button
              onClick={props.onStop}
              disabled={props.stopPending}
              className="flex items-center gap-1.5 rounded-lg border border-[#d8d0c4] bg-white/70 px-3 py-1.5 text-[var(--euler-graphite)] transition-colors hover:bg-white disabled:opacity-50"
            >
              <Square className="w-3 h-3 fill-current" />
              <span>停止</span>
            </button>
          </>
        )}
        {(status === 'paused' || status === 'failed') && (
          <>
            <span className="font-medium text-[var(--euler-copper)]">{status === 'paused' ? '已暂停' : '失败'}</span>
            <button
              onClick={props.onResume}
              disabled={props.resumePending}
              className="flex items-center gap-1.5 rounded-lg bg-[var(--euler-blue)] px-3 py-1.5 text-white transition-colors hover:bg-[#344b56] disabled:opacity-50"
            >
              <svg className="w-3 h-3 fill-current" viewBox="0 0 24 24"><polygon points="5,3 19,12 5,21" /></svg>
              <span>{props.hasCheckpoint ? '从断点继续' : '重新运行'}</span>
            </button>
          </>
        )}
        {status === 'completed' && <span className="font-medium text-[var(--euler-sage)]">已完成</span>}
        {status === 'cancelled' && <span className="font-medium text-[#7d746a]">已停止</span>}

        {props.hasTask && (
          <div className="flex items-center gap-1 border-l border-[#ded4c6] pl-2">
            {panels.map((p) => {
              const open = layout.isOpen(p.id);
              const badge = p.badge?.(panelCtx);
              return (
                <button
                  key={p.id}
                  onClick={() => layout.toggle(p.id)}
                  title={p.title}
                  aria-label={p.title}
                  aria-pressed={open}
                  className={`relative flex items-center gap-1 rounded-lg px-2 py-1.5 transition-colors ${
                    open
                      ? 'bg-[#eae0d0] text-[var(--euler-ink)]'
                      : 'text-[#8a8176] hover:bg-[#eee8dc] hover:text-[var(--euler-ink)]'
                  }`}
                >
                  <p.icon className="h-4 w-4" />
                  {badge != null && (
                    <span className="text-[10px] font-medium tabular-nums text-[var(--euler-blue)]">{badge}</span>
                  )}
                </button>
              );
            })}
            <button
              onClick={props.onShare}
              disabled={props.sharing}
              title="导出 HTML"
              className="rounded-lg p-2 text-[#8a8176] transition-colors hover:bg-[#eee8dc] hover:text-[var(--euler-ink)] disabled:opacity-50"
            >
              {props.sharing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Share2 className="w-4 h-4" />}
            </button>
          </div>
        )}
      </div>
    </header>
  );
}

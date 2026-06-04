import { X } from 'lucide-react';
import type { ReactNode } from 'react';
import { Panel, PanelGroup } from 'react-resizable-panels';
import DockResizeHandle from './DockResizeHandle';
import { panelsForDock } from '../../panels/registry';
import type { PanelDef, PanelContext } from '../../panels/types';
import type { PanelLayout } from '../../hooks/usePanelLayout';

/** Stack a dock's open panels, each with a uniform chrome header (title + live
 * badge + close). Panels themselves render only their body. */
function PanelHost({ panels, ctx, layout }: { panels: PanelDef[]; ctx: PanelContext; layout: PanelLayout }) {
  return (
    <div className="flex h-full min-h-0 flex-col divide-y divide-[#ded4c6] bg-[#fbf7ef]/90">
      {panels.map((p) => {
        const badge = p.badge?.(ctx);
        return (
          <div key={p.id} className="flex min-h-0 flex-1 flex-col">
            <div className="flex flex-shrink-0 items-center gap-2 border-b border-[#ded4c6] bg-[#fbf7ef]/95 px-3 py-1.5">
              <p.icon className="h-3.5 w-3.5 text-[var(--euler-sage)]" />
              <span className="text-xs font-semibold text-[var(--euler-graphite)]">{p.title}</span>
              {p.status === 'reserved' && (
                <span className="rounded-full bg-[#eef2f4] px-1.5 py-0.5 text-[10px] text-[var(--euler-blue)]">soon</span>
              )}
              {badge != null && (
                <span className="rounded-full bg-[#eef2f4] px-1.5 py-0.5 text-[10px] font-medium text-[var(--euler-blue)]">
                  {badge}
                </span>
              )}
              <button
                onClick={() => layout.closePanel(p.id)}
                className="ml-auto rounded p-1 text-[#8a8176] transition-colors hover:bg-[#eee8dc] hover:text-[var(--euler-ink)]"
                title="关闭"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
            <div className="min-h-0 flex-1 overflow-y-auto">{p.render(ctx)}</div>
          </div>
        );
      })}
    </div>
  );
}

/**
 * Resizable dock shell: center (conversation) + right dock + bottom dock. Empty
 * docks collapse (conditional render) and the center fills the space. Sizes
 * persist via PanelGroup autoSaveId. On narrow screens docks become a single
 * floating bottom drawer.
 */
export default function AppShell({
  children,
  ctx,
  layout,
  narrow,
}: {
  children: ReactNode;
  ctx: PanelContext;
  layout: PanelLayout;
  narrow: boolean;
}) {
  const rightPanels = panelsForDock('right').filter((p) => layout.isOpen(p.id));
  const bottomPanels = panelsForDock('bottom').filter((p) => layout.isOpen(p.id));

  if (narrow) {
    const drawer = [...rightPanels, ...bottomPanels];
    return (
      <div className="relative flex-1 overflow-hidden">
        <div className="h-full overflow-hidden">{children}</div>
        {drawer.length > 0 && (
          <div className="absolute inset-x-0 bottom-0 z-30 h-[62%] border-t border-[#ded4c6] shadow-[0_-10px_30px_rgba(39,35,31,0.14)]">
            <PanelHost panels={drawer} ctx={ctx} layout={layout} />
          </div>
        )}
      </div>
    );
  }

  return (
    <PanelGroup direction="horizontal" autoSaveId="euler-dock-h" className="flex-1">
      <Panel id="center" order={2} minSize={30} className="flex flex-col">
        <PanelGroup direction="vertical" autoSaveId="euler-dock-v" className="flex-1">
          <Panel id="center-main" order={1} minSize={30} className="overflow-hidden">
            {children}
          </Panel>
          {bottomPanels.length > 0 && (
            <>
              <DockResizeHandle direction="vertical" />
              <Panel id="bottom" order={2} defaultSize={36} minSize={15} className="overflow-hidden">
                <PanelHost panels={bottomPanels} ctx={ctx} layout={layout} />
              </Panel>
            </>
          )}
        </PanelGroup>
      </Panel>
      {rightPanels.length > 0 && (
        <>
          <DockResizeHandle direction="horizontal" />
          <Panel id="right" order={3} defaultSize={26} minSize={14} className="overflow-hidden">
            <PanelHost panels={rightPanels} ctx={ctx} layout={layout} />
          </Panel>
        </>
      )}
    </PanelGroup>
  );
}

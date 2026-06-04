import { PanelResizeHandle } from 'react-resizable-panels';

/** Themed resize handle between docks (replaces the old hand-rolled mousemove). */
export default function DockResizeHandle({ direction = 'horizontal' }: { direction?: 'horizontal' | 'vertical' }) {
  const isH = direction === 'horizontal';
  return (
    <PanelResizeHandle
      className={
        isH
          ? 'group relative w-1.5 cursor-col-resize bg-[#ded4c6]/40 transition-colors hover:bg-[var(--euler-sage)]/50 data-[resize-handle-state=drag]:bg-[var(--euler-sage)]'
          : 'group relative h-1.5 cursor-row-resize bg-[#ded4c6]/40 transition-colors hover:bg-[var(--euler-sage)]/50 data-[resize-handle-state=drag]:bg-[var(--euler-sage)]'
      }
    />
  );
}

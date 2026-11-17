import { useState } from 'react';
import { ChevronDown, ChevronRight, Cpu, Loader2 } from 'lucide-react';
import type { LiveContext } from '../types/trajectory';
import { tokenLabel } from '../utils/blocks';
import { BlockList } from '../components/trajectory/BlockRenderer';
import type { PanelContext } from './types';

const ROLE_STYLE: Record<string, string> = {
  system: 'bg-[#eee8dc] text-[#7d746a]',
  user: 'bg-[#e6edf0] text-[var(--euler-blue)]',
  assistant: 'bg-[#e4ece7] text-[var(--euler-sage)]',
  tool: 'bg-[#fbe7d8] text-[var(--euler-copper)]',
};

function roleStyle(role: string): string {
  return ROLE_STYLE[role] ?? 'bg-[#eee8dc] text-[#7d746a]';
}

/** Show every context window that has content — main first, then by agent and
 * run order. Finished worker runs stay listed (with their final size) so they
 * don't vanish the moment a worker completes; active ones are highlighted. */
function selectContexts(contexts: LiveContext[]): LiveContext[] {
  return contexts
    .filter((c) => c.messages.length > 0)
    .sort((a, b) => {
      const am = a.agent === 'main_agent';
      const bm = b.agent === 'main_agent';
      if (am !== bm) return am ? -1 : 1;
      if (a.agent !== b.agent) return a.agent.localeCompare(b.agent);
      return a.run_index - b.run_index;
    });
}

function ContextSection({ ctx, defaultOpen }: { ctx: LiveContext; defaultOpen: boolean }) {
  const [open, setOpen] = useState(defaultOpen);
  return (
    <div className="overflow-hidden rounded-lg border border-[#e0d6c8] bg-white/55">
      <button
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center gap-2 px-3 py-2 text-left transition-colors hover:bg-[#f2eadf]"
      >
        {open ? <ChevronDown className="h-4 w-4 text-[#8a8176]" /> : <ChevronRight className="h-4 w-4 text-[#8a8176]" />}
        {ctx.is_active ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin text-[var(--euler-copper)]" />
        ) : (
          <Cpu className="h-3.5 w-3.5 text-[#8a8176]" />
        )}
        <span className="text-sm font-medium text-[var(--euler-graphite)]">{ctx.agent}</span>
        <span className="text-xs text-[#aaa196]">#{ctx.run_index}</span>
        <span className="ml-auto rounded-full bg-[#eef2f4] px-2 py-0.5 text-xs text-[var(--euler-blue)]">
          {tokenLabel(ctx.token_estimate)} tok
        </span>
      </button>
      {open && (
        <div className="space-y-3 border-t border-[#eee3d5] px-3 py-3">
          {ctx.messages.length === 0 && <p className="text-xs text-[#8a8176]">（上下文为空）</p>}
          {ctx.messages.map((msg, idx) => (
            <div key={idx} className="space-y-1.5">
              <span className={`inline-block rounded px-1.5 py-0.5 text-[10px] font-medium uppercase ${roleStyle(msg.role)}`}>
                {msg.role}
              </span>
              <BlockList blocks={msg.blocks} />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

/** Context panel: the real LLM context window(s) right now — main + active
 * workers side by side, with each agent's token estimate. */
export default function ContextPanel({ trajectory }: PanelContext) {
  if (!trajectory) {
    return <div className="p-4 text-sm text-[#8a8176]">暂无上下文</div>;
  }
  const shown = selectContexts(trajectory.contexts);

  return (
    <div className="flex h-full flex-col">
      {/* Prominent total token line — clearly visible when the panel is open. */}
      <div className="flex items-center gap-2 border-b border-[#eee3d5] bg-white/40 px-4 py-2">
        <Cpu className="h-4 w-4 text-[var(--euler-sage)]" />
        <span className="text-lg font-semibold text-[var(--euler-blue)]">{tokenLabel(trajectory.context_tokens)}</span>
        <span className="text-xs text-[#8a8176]">tokens · 所有 LLM 已占用上下文</span>
      </div>
      <div className="flex-1 space-y-2 overflow-y-auto p-3">
        {shown.length === 0 && <p className="px-1 text-sm text-[#8a8176]">暂无上下文</p>}
        {shown.map((c) => (
          <ContextSection
            key={`${c.agent}-${c.run_index}`}
            ctx={c}
            defaultOpen={c.is_active || c.agent === 'main_agent' || shown.length <= 2}
          />
        ))}
      </div>
    </div>
  );
}

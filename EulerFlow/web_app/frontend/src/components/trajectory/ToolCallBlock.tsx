import { useState } from 'react';
import { ChevronDown, ChevronRight, Code, Globe, Lightbulb, Search, Users, Wrench } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { ToolResultBlock, ToolUseBlock } from '../../types/trajectory';
import { detectSearchResults, safeJson, toolDisplay, toolResultText, type ToolKind } from '../../utils/blocks';
import SearchResultChips from './SearchResultChips';

const ICONS: Record<ToolKind, LucideIcon> = {
  search: Search,
  read: Globe,
  code: Code,
  reasoning: Lightbulb,
  subtask: Users,
  default: Wrench,
};

const ICON_COLOR: Record<ToolKind, string> = {
  search: 'text-[var(--euler-blue)]',
  read: 'text-[var(--euler-sage)]',
  code: 'text-[var(--euler-copper)]',
  reasoning: 'text-[#b28a34]',
  subtask: 'text-[var(--euler-copper)]',
  default: 'text-[#8a8176]',
};

/** Render one tool_use block paired with its tool_result (if present). */
export default function ToolCallBlock({ tool, result }: { tool: ToolUseBlock; result?: ToolResultBlock }) {
  const [expanded, setExpanded] = useState(false);
  const d = toolDisplay(tool);
  const Icon = ICONS[d.kind];
  const searchResults = result && !result.is_error ? detectSearchResults(result.content) : null;
  const resultText = result ? toolResultText(result) : '';
  const hasArgs = Object.keys(tool.input || {}).length > 0;

  return (
    <div className="space-y-2">
      {/* Action line */}
      <div className="flex items-start gap-2">
        <Icon className={`mt-0.5 h-4 w-4 flex-shrink-0 ${ICON_COLOR[d.kind]}`} />
        <div className="flex-1 min-w-0">
          <span className="text-[var(--euler-graphite)]">{d.action}</span>
          {d.detail && (
            <span className="ml-1 font-medium text-[var(--euler-ink)] break-words">
              {d.kind === 'read' ? (
                <a href={d.detail} target="_blank" rel="noopener noreferrer" className="text-[var(--euler-blue)] hover:underline">
                  {d.detail}
                </a>
              ) : (
                d.detail
              )}
            </span>
          )}
        </div>
      </div>

      {/* Search results as chips */}
      {searchResults && <SearchResultChips results={searchResults} />}

      {/* Expandable details for non-search tools (args + raw result) */}
      {!searchResults && (hasArgs || resultText) && d.kind !== 'read' && (
        <div className="ml-6">
          <button
            onClick={() => setExpanded((e) => !e)}
            className="flex items-center gap-1 text-xs text-[#8a8176] hover:text-[var(--euler-ink)]"
          >
            {expanded ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
            <span>{expanded ? '收起' : '查看详情'}</span>
            {result?.is_error && <span className="text-[var(--euler-copper)]">· 出错</span>}
          </button>
          {expanded && (
            <div className="mt-1 space-y-1">
              {hasArgs && (
                <pre className="max-h-40 overflow-auto whitespace-pre-wrap rounded border border-[#ded4c6] bg-white/60 p-2 text-xs text-[#6f665d]">
                  {safeJson(tool.input)}
                </pre>
              )}
              {resultText && (
                <pre className={`max-h-48 overflow-auto whitespace-pre-wrap rounded border p-2 text-xs ${result?.is_error ? 'border-[#e3b9a4] bg-[#fff4ee] text-[#9d4d2d]' : 'border-[#ded4c6] bg-white/60 text-[#6f665d]'}`}>
                  {resultText.length > 4000 ? resultText.slice(0, 4000) + '\n…(truncated)' : resultText}
                </pre>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

import { safeExternalUrl } from '../../utils/safeReport';
import { useState } from 'react';
import { ChevronDown, ChevronRight, Code, Globe, Lightbulb, Search, Users, Wrench } from 'lucide-react';
import type { LucideIcon } from 'lucide-react';
import type { ToolResultBlock, ToolUseBlock } from '../../types/trajectory';
import { parseScrape, parseSearch, safeJson, toolDisplay, toolResultText, type ToolKind } from '../../utils/blocks';
import SearchResults from './SearchResults';
import ReadResultCard from './ReadResultCard';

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

  const scrape = result ? parseScrape(result.content) : null;
  const search = !scrape && result && !result.is_error ? parseSearch(result.content) : null;
  const resultText = result ? toolResultText(result) : '';
  const hasArgs = Object.keys(tool.input || {}).length > 0;
  // Action line stays a one-line summary; the URL/query is shown there so the
  // collapsed row is meaningful, and the rich card/args live behind the toggle.
  const showDetail = !!d.detail;
  const hasBody = !!scrape || !!search || hasArgs || !!resultText;

  return (
    <div className="space-y-2">
      {/* Action line */}
      <div className="flex items-start gap-2">
        <Icon className={`mt-0.5 h-4 w-4 flex-shrink-0 ${ICON_COLOR[d.kind]}`} />
        <div className="min-w-0 flex-1">
          <span className="text-[var(--euler-graphite)]">{d.action}</span>
          {showDetail && (
            <span className="ml-1 break-words font-medium text-[var(--euler-ink)]">
              {d.kind === 'read' ? (
                <a href={safeExternalUrl(d.detail) || undefined} target="_blank" rel="noopener noreferrer" className="text-[var(--euler-blue)] hover:underline">
                  {d.detail}
                </a>
              ) : (
                d.detail
              )}
            </span>
          )}
        </div>
      </div>

      {hasBody && (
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
            <div className="mt-2 space-y-1">
              {scrape ? (
                <ReadResultCard scrape={scrape} question={String(tool.input?.info_to_extract || '') || undefined} />
              ) : search ? (
                <SearchResults data={search} />
              ) : (
                <>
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
                </>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

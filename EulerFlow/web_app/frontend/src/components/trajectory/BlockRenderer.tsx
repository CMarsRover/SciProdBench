import { useState, type ReactNode } from 'react';
import { Brain, ChevronDown, ChevronRight } from 'lucide-react';
import type { Block, ToolResultBlock, ToolUseBlock } from '../../types/trajectory';
import { parseScrape, parseSearch, toolResultText } from '../../utils/blocks';
import MarkdownRenderer from '../common/MarkdownRenderer';
import ToolCallBlock from './ToolCallBlock';
import SearchResults from './SearchResults';
import ReadResultCard from './ReadResultCard';

/** Foldable reasoning block with a 2-line preview. */
export function ThinkingSection({ content, defaultExpanded = false }: { content: string; defaultExpanded?: boolean }) {
  const [expanded, setExpanded] = useState(defaultExpanded);
  const lines = content.split('\n');
  const preview = lines.slice(0, 2).join('\n');
  const hasMore = lines.length > 2 || preview.length < content.length;

  return (
    <div className="overflow-hidden rounded-lg border border-[#ded4c6] bg-white/65">
      <button
        onClick={() => setExpanded((e) => !e)}
        className="flex w-full items-center gap-2 px-3 py-2 text-sm font-medium text-[var(--euler-graphite)] transition-colors hover:bg-[#f2eadf]"
      >
        {expanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
        <Brain className="w-4 h-4" />
        <span>推理</span>
      </button>
      <div className="border-t border-[#ded4c6] bg-[#fbf7ef]/70 px-3 py-2">
        <pre
          className={`whitespace-pre-wrap text-sm leading-relaxed text-[#5f574f] ${!expanded ? 'line-clamp-2 overflow-hidden' : ''}`}
          style={{ wordBreak: 'break-word', overflowWrap: 'anywhere' }}
        >
          {expanded ? content : preview}
        </pre>
        {!expanded && hasMore && <span className="text-xs text-[#8a8176]">...</span>}
      </div>
    </div>
  );
}

/** Markdown text content. */
export function TextContent({ content }: { content: string }) {
  if (!content.trim()) return null;
  return (
    <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
      <MarkdownRenderer content={content} />
    </div>
  );
}

/** A standalone tool_result (no preceding tool_use) — e.g. an injected result. */
function ToolResultCard({ block }: { block: ToolResultBlock }) {
  const scrape = parseScrape(block.content);
  if (scrape) return <ReadResultCard scrape={scrape} />;
  const search = !block.is_error ? parseSearch(block.content) : null;
  if (search) return <SearchResults data={search} />;
  const text = toolResultText(block);
  if (!text) return null;
  return (
    <pre
      className={`max-h-48 overflow-auto whitespace-pre-wrap rounded border p-2 text-xs ${
        block.is_error ? 'border-[#e3b9a4] bg-[#fff4ee] text-[#9d4d2d]' : 'border-[#ded4c6] bg-white/60 text-[#6f665d]'
      }`}
    >
      {text.length > 4000 ? text.slice(0, 4000) + '\n…(truncated)' : text}
    </pre>
  );
}

/**
 * Render an ordered list of blocks, pairing each tool_use with its matching
 * tool_result (by tool_use_id, else the next unconsumed result).
 */
export function BlockList({ blocks, thinkingExpanded = false }: { blocks: Block[]; thinkingExpanded?: boolean }) {
  const consumed = new Set<number>();
  const out: ReactNode[] = [];

  const findResult = (use: ToolUseBlock, from: number): number => {
    // Prefer an id match anywhere after `from`.
    if (use.id) {
      for (let j = from; j < blocks.length; j++) {
        const b = blocks[j];
        if (!consumed.has(j) && b.type === 'tool_result' && b.tool_use_id === use.id) return j;
      }
    }
    // Fall back to the next unconsumed tool_result.
    for (let j = from; j < blocks.length; j++) {
      const b = blocks[j];
      if (!consumed.has(j) && b.type === 'tool_result') return j;
    }
    return -1;
  };

  blocks.forEach((block, i) => {
    if (consumed.has(i)) return;
    if (block.type === 'tool_use') {
      const ri = findResult(block, i + 1);
      const result = ri >= 0 ? (blocks[ri] as ToolResultBlock) : undefined;
      if (ri >= 0) consumed.add(ri);
      out.push(<ToolCallBlock key={i} tool={block} result={result} />);
    } else if (block.type === 'tool_result') {
      out.push(<ToolResultCard key={i} block={block} />);
    } else if (block.type === 'thinking') {
      out.push(<ThinkingSection key={i} content={block.thinking} defaultExpanded={thinkingExpanded} />);
    } else {
      out.push(<TextContent key={i} content={block.text} />);
    }
  });

  return <div className="space-y-3">{out}</div>;
}

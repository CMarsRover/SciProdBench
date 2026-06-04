// Shared Block helpers used by both the live renderer and the HTML export, so
// the web view and the exported file are always in sync.

import type { Block, ToolResultBlock, ToolUseBlock } from '../types/trajectory';

export interface SearchResult {
  title?: string;
  link?: string;
  url?: string;
  favicon?: string;
  snippet?: string;
}

export type ToolKind = 'search' | 'read' | 'code' | 'reasoning' | 'subtask' | 'default';

export interface ToolDisplay {
  kind: ToolKind;
  action: string;
  detail: string;
}

/** Flatten one block to plain text (for token estimates / previews). */
export function blockText(block: Block): string {
  switch (block.type) {
    case 'text':
      return block.text;
    case 'thinking':
      return block.thinking;
    case 'tool_use':
      return `${block.name} ${safeJson(block.input)}`;
    case 'tool_result':
      return typeof block.content === 'string' ? block.content : safeJson(block.content);
    default:
      return '';
  }
}

export function blocksToPlainText(blocks: Block[]): string {
  return blocks.map(blockText).filter(Boolean).join('\n');
}

export function safeJson(value: unknown): string {
  try {
    return JSON.stringify(value, null, 2);
  } catch {
    return String(value);
  }
}

/** Human-friendly action label + icon kind for a tool_use block. */
export function toolDisplay(block: ToolUseBlock): ToolDisplay {
  const name = (block.name || '').toLowerCase();
  const input = block.input || {};
  const get = (...keys: string[]): string => {
    for (const k of keys) {
      const v = input[k];
      if (v) return String(v);
    }
    return '';
  };

  if (name.includes('execute_subtask') || name.includes('subtask') || name.includes('delegate')) {
    return { kind: 'subtask', action: '委派子任务', detail: get('task_description', 'subtask', 'description') };
  }
  if (name.includes('search') || name.includes('google')) {
    const q = get('query', 'search_query', 'q');
    return { kind: 'search', action: '检索', detail: q ? `"${q}"` : '' };
  }
  if (name.includes('scrape') || name.includes('read') || name.includes('fetch') || name.includes('browse')) {
    return { kind: 'read', action: '阅读', detail: get('url', 'webpage_url', 'link') };
  }
  if (name.includes('python') || name.includes('code') || name.includes('execute')) {
    return { kind: 'code', action: '运行代码', detail: '' };
  }
  if (name.includes('reason')) {
    return { kind: 'reasoning', action: '推理', detail: '' };
  }
  return { kind: 'default', action: block.name || '工具', detail: '' };
}

/** Detect a search-result list inside a tool_result content or arbitrary value. */
export function detectSearchResults(content: unknown): SearchResult[] | null {
  const tryParse = (val: unknown): unknown => {
    if (typeof val === 'string') {
      try {
        return JSON.parse(val);
      } catch {
        return null;
      }
    }
    return val;
  };

  const parsed = tryParse(content);
  if (!parsed || typeof parsed !== 'object') return null;
  const obj = parsed as Record<string, unknown>;
  const candidates = [obj.organic, obj.organic_results, obj.results];
  for (const c of candidates) {
    if (Array.isArray(c) && c.length > 0) return c.slice(0, 10) as SearchResult[];
  }
  if (Array.isArray(parsed) && parsed.length > 0) {
    const first = parsed[0] as SearchResult;
    if (first && (first.link || first.url)) return (parsed as SearchResult[]).slice(0, 10);
  }
  return null;
}

export function faviconFor(result: SearchResult): string {
  if (result.favicon) return result.favicon;
  const url = result.link || result.url || '';
  if (!url) return '';
  try {
    return `https://www.google.com/s2/favicons?domain=${new URL(url).hostname}&sz=32`;
  } catch {
    return '';
  }
}

export function toolResultText(block: ToolResultBlock): string {
  return typeof block.content === 'string' ? block.content : safeJson(block.content);
}

/** Compact token label, e.g. 12345 -> "≈12.3k". */
export function tokenLabel(tokens: number): string {
  if (!tokens) return '0';
  if (tokens < 1000) return `≈${tokens}`;
  return `≈${(tokens / 1000).toFixed(1)}k`;
}

/** Remove <think>…</think> blocks from a final answer / summary string. */
export function stripThink(text: string): string {
  return text
    .replace(/<think>[\s\S]*?<\/think>/gi, '')
    .replace(/<think>[\s\S]*$/i, '')
    .trim();
}

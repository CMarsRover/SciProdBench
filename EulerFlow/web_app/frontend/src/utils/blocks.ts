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
  if (
    name.includes('scrape') ||
    name.includes('read') ||
    name.includes('fetch') ||
    name.includes('browse') ||
    name.includes('jina') ||
    name.includes('webpage')
  ) {
    return { kind: 'read', action: '阅读', detail: get('url', 'webpage_url', 'link') };
  }
  if (
    name.includes('python') ||
    name.includes('code') ||
    name.includes('execute') ||
    name.includes('command') ||
    name.includes('bash') ||
    name.includes('shell') ||
    name.includes('sandbox')
  ) {
    return { kind: 'code', action: '运行代码', detail: get('command', 'cmd') };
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
  return faviconForUrl(result.link || result.url || '');
}

export function faviconForUrl(url: string): string {
  if (!url) return '';
  try {
    return `https://www.google.com/s2/favicons?domain=${new URL(url).hostname}&sz=64`;
  } catch {
    return '';
  }
}

export function domainOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '');
  } catch {
    return '';
  }
}

// --- Serper search results (rich) ---

export interface SearchHit {
  title?: string;
  link?: string;
  url?: string;
  snippet?: string;
  date?: string;
  position?: number;
}

export interface AnswerBox {
  answer?: string;
  snippet?: string;
  title?: string;
  link?: string;
}

export interface KnowledgeGraph {
  title?: string;
  type?: string;
  description?: string;
  descriptionLink?: string;
  attributes?: Record<string, string>;
}

export interface SearchParsed {
  query?: string;
  answerBox: AnswerBox | null;
  knowledgeGraph: KnowledgeGraph | null;
  organic: SearchHit[];
}

/** Tool-result content may be a string, a raw object/array, or Anthropic's
 * ``[{type:'text', text}]`` block list. Flatten text-block lists to their text. */
function unwrapContent(content: unknown): unknown {
  if (
    Array.isArray(content) &&
    content.length > 0 &&
    typeof content[0] === 'object' &&
    content[0] !== null &&
    (content[0] as Record<string, unknown>).type === 'text'
  ) {
    return content
      .map((b) => (typeof (b as Record<string, unknown>)?.text === 'string' ? (b as Record<string, unknown>).text : ''))
      .join('');
  }
  return content;
}

function asObject(content: unknown): Record<string, unknown> | unknown[] | null {
  const raw = unwrapContent(content);
  if (typeof raw === 'string') {
    try {
      return JSON.parse(raw);
    } catch {
      return null;
    }
  }
  if (raw && typeof raw === 'object') return raw as Record<string, unknown>;
  return null;
}

/** Parse a Serper-style search tool_result into answer box / knowledge graph /
 * organic hits. Returns null when the content is not a search payload. */
export function parseSearch(content: unknown): SearchParsed | null {
  const parsed = asObject(content);
  if (!parsed) return null;

  if (Array.isArray(parsed)) {
    const first = parsed[0] as SearchHit | undefined;
    if (first && (first.link || first.url)) {
      return { answerBox: null, knowledgeGraph: null, organic: (parsed as SearchHit[]).slice(0, 12) };
    }
    return null;
  }

  const obj = parsed as Record<string, unknown>;
  const organicRaw = (obj.organic || obj.organic_results || obj.results) as SearchHit[] | undefined;
  const answerBox = (obj.answerBox || obj.answer_box) as AnswerBox | undefined;
  const knowledgeGraph = (obj.knowledgeGraph || obj.knowledge_graph) as KnowledgeGraph | undefined;
  if (!Array.isArray(organicRaw) && !answerBox && !knowledgeGraph) return null;

  const params = obj.searchParameters as { q?: string } | undefined;
  return {
    query: params?.q,
    answerBox: answerBox ?? null,
    knowledgeGraph: knowledgeGraph ?? null,
    organic: Array.isArray(organicRaw) ? organicRaw.slice(0, 12) : [],
  };
}

// --- Jina scrape_and_extract_info result ---

export interface ScrapeParsed {
  url: string;
  extracted: string;
  success: boolean;
  error: string;
  chars?: number;
  tokens?: number;
}

/** Parse a jina ``scrape_and_extract_info`` tool_result. Null if not one. */
export function parseScrape(content: unknown): ScrapeParsed | null {
  const parsed = asObject(content);
  if (!parsed || Array.isArray(parsed)) return null;
  const obj = parsed as Record<string, unknown>;
  if (!('extracted_info' in obj) && !('scrape_stats' in obj)) return null;
  const stats = (obj.scrape_stats as Record<string, unknown>) || {};
  return {
    url: String(obj.url || ''),
    extracted: String(obj.extracted_info || ''),
    success: obj.success !== false,
    error: String(obj.error || ''),
    chars: typeof stats.char_count === 'number' ? (stats.char_count as number) : undefined,
    tokens: typeof obj.tokens_used === 'number' ? (obj.tokens_used as number) : undefined,
  };
}

export function toolResultText(block: ToolResultBlock): string {
  const raw = unwrapContent(block.content);
  return typeof raw === 'string' ? raw : safeJson(raw);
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

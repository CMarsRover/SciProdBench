import { marked } from 'marked';
// KaTeX stylesheet inlined into the exported HTML so the file is self-contained offline.
import katexCss from 'katex/dist/katex.min.css?inline';
import type { Task } from '../types/task';
import type { Block, LiveContext, ToolResultBlock, ToolUseBlock, Trajectory, WorkerRun } from '../types/trajectory';
import { prepareReportMarkdown } from './markdown';
import {
  domainOf,
  faviconForUrl,
  parseScrape,
  parseSearch,
  safeJson,
  stripThink,
  tokenLabel,
  toolDisplay,
  toolResultText,
  type ScrapeParsed,
  type SearchParsed,
} from './blocks';

// Markdown links open in a new tab.
const renderer = new marked.Renderer();
renderer.link = ({ href, title, text }: { href: string; title?: string | null; text: string }) =>
  `<a href="${href}"${title ? ` title="${title}"` : ''} target="_blank" rel="noopener noreferrer" style="color:#405b68">${text}</a>`;
marked.setOptions({ renderer, gfm: true, breaks: true });

function md(text: string): string {
  // Same preprocessing as the live MarkdownRenderer: KaTeX math + citations.
  return text ? String(marked.parse(prepareReportMarkdown(text))) : '';
}

function esc(s: string): string {
  return s.replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c] as string);
}

// --- block rendering (mirrors components/trajectory/BlockRenderer) ---

function renderSearch(data: SearchParsed): string {
  const answer = data.answerBox?.answer || data.answerBox?.snippet;
  const ab = answer
    ? `<div class="answerbox"><div class="muted">直接答案</div><div class="prose">${md(answer)}</div>${data.answerBox?.link ? `<a href="${esc(data.answerBox.link)}" target="_blank" rel="noopener noreferrer">${esc(domainOf(data.answerBox.link))}</a>` : ''}</div>`
    : '';
  const kg = data.knowledgeGraph?.title
    ? `<div class="kg"><strong>${esc(data.knowledgeGraph.title)}</strong>${data.knowledgeGraph.type ? `<div class="muted">${esc(data.knowledgeGraph.type)}</div>` : ''}${data.knowledgeGraph.description ? `<p>${esc(data.knowledgeGraph.description)}</p>` : ''}</div>`
    : '';
  const hits = data.organic
    .map((h) => {
      const url = h.link || h.url || '';
      const domain = domainOf(url);
      const favicon = faviconForUrl(url);
      const icon = favicon ? `<img src="${esc(favicon)}" class="favicon" onerror="this.style.visibility='hidden'"/>` : '🌐';
      return `<a class="hit" href="${esc(url)}" target="_blank" rel="noopener noreferrer"><div class="hit-meta">${icon}<span>${esc(domain)}</span>${h.date ? ` · ${esc(h.date)}` : ''}</div><div class="hit-title">${esc(h.title || url)}</div>${h.snippet ? `<div class="hit-snippet">${esc(h.snippet)}</div>` : ''}</a>`;
    })
    .join('');
  const list = data.organic.length ? `<div class="muted">找到 ${data.organic.length} 条结果</div><div class="hits">${hits}</div>` : '';
  return `<div class="search">${ab}${kg}${list}</div>`;
}

function renderScrape(scrape: ScrapeParsed, question?: string): string {
  const domain = domainOf(scrape.url);
  const favicon = faviconForUrl(scrape.url);
  const icon = favicon ? `<img src="${esc(favicon)}" class="favicon" onerror="this.style.visibility='hidden'"/>` : '🌐';
  const header = `<div class="read-head">${icon}<a href="${esc(scrape.url)}" target="_blank" rel="noopener noreferrer">${esc(domain || scrape.url)}</a></div>`;
  const q = question ? `<div class="muted">提取：${esc(question)}</div>` : '';
  const body = scrape.success
    ? `<div class="prose">${md(scrape.extracted || '（无提取内容）')}</div>`
    : `<pre class="err">${esc(scrape.error || '抓取失败')}</pre>`;
  const stats = scrape.chars || scrape.tokens
    ? `<div class="muted">${scrape.chars ? `${scrape.chars.toLocaleString()} 字` : ''}${scrape.chars && scrape.tokens ? ' · ' : ''}${scrape.tokens ? `${scrape.tokens.toLocaleString()} tokens` : ''}</div>`
    : '';
  return `<div class="read">${header}<div class="read-body">${q}${body}${stats}</div></div>`;
}

function renderToolCall(use: ToolUseBlock, result?: ToolResultBlock): string {
  const d = toolDisplay(use);
  const scrape = result ? parseScrape(result.content) : null;
  const search = !scrape && result && !result.is_error ? parseSearch(result.content) : null;
  // Action line keeps the URL/query so the collapsed row is meaningful.
  const detail = d.detail
    ? d.kind === 'read'
      ? ` <a href="${esc(d.detail)}" target="_blank" rel="noopener noreferrer" style="color:#405b68">${esc(d.detail)}</a>`
      : ` <strong>${esc(d.detail)}</strong>`
    : '';
  const head = `<div class="tool"><span class="tool-action">🛠 ${esc(d.action)}</span>${detail}</div>`;

  let body: string;
  if (scrape) {
    body = renderScrape(scrape, String(use.input?.info_to_extract || '') || undefined);
  } else if (search) {
    body = renderSearch(search);
  } else {
    const args = Object.keys(use.input || {}).length ? safeJson(use.input) : '';
    const resText = result ? toolResultText(result) : '';
    if (!args && !resText) return head;
    body =
      (args ? `<div class="muted">参数</div><pre>${esc(args)}</pre>` : '') +
      (resText ? `<div class="muted">${result?.is_error ? '错误' : '结果'}</div><pre class="${result?.is_error ? 'err' : ''}">${esc(resText.slice(0, 6000))}</pre>` : '');
  }
  return `${head}<details class="tool-details"><summary>查看详情</summary>${body}</details>`;
}

function renderBlocks(blocks: Block[]): string {
  const consumed = new Set<number>();
  const parts: string[] = [];

  const findResult = (use: ToolUseBlock, from: number): number => {
    if (use.id) {
      for (let j = from; j < blocks.length; j++) {
        const b = blocks[j];
        if (!consumed.has(j) && b.type === 'tool_result' && b.tool_use_id === use.id) return j;
      }
    }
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
      parts.push(renderToolCall(block, result));
    } else if (block.type === 'tool_result') {
      const scrape = parseScrape(block.content);
      const search = !scrape && !block.is_error ? parseSearch(block.content) : null;
      if (scrape) parts.push(renderScrape(scrape));
      else if (search) parts.push(renderSearch(search));
      else parts.push(`<pre class="${block.is_error ? 'err' : ''}">${esc(toolResultText(block).slice(0, 6000))}</pre>`);
    } else if (block.type === 'thinking') {
      parts.push(`<details class="think"><summary>推理</summary><pre>${esc(block.thinking)}</pre></details>`);
    } else if (block.type === 'text') {
      if (block.text.trim()) parts.push(`<div class="prose">${md(block.text)}</div>`);
    }
  });
  return parts.join('');
}

function renderWorker(run: WorkerRun): string {
  const badge = run.status === 'truncated' ? '截断' : run.status === 'running' ? '进行中' : '完成';
  return `<details class="worker"><summary>🤖 ${esc(run.worker_name)} #${run.run_index} <span class="badge">${badge}</span>${run.subtask ? ` — ${esc(run.subtask)}` : ''}</summary><div class="worker-body">${renderBlocks(run.blocks)}</div></details>`;
}

function renderTurn(turn: { blocks: Block[]; worker_runs: WorkerRun[] }): string {
  const body = renderBlocks(turn.blocks) + turn.worker_runs.map(renderWorker).join('');
  if (!body) return '';
  return `<div class="turn">${body}</div>`;
}

function renderPlan(plan: Trajectory['plan']): string {
  if (!plan.length) return '';
  const top = plan.filter((p) => !p.parent_id);
  const byParent: Record<string, typeof plan> = {};
  plan.forEach((p) => {
    if (p.parent_id) (byParent[p.parent_id] ||= []).push(p);
  });
  const mark = (s: string) => (s === 'done' ? '✓' : s === 'in_progress' ? '▸' : s === 'cancelled' ? '✕' : '○');
  const row = (p: (typeof plan)[number], depth: number): string => {
    const kids = (byParent[p.id] || []).map((c) => row(c, depth + 1)).join('');
    return `<li style="margin-left:${depth * 16}px"><span class="mark">${mark(p.status)}</span> ${esc(p.description)}${p.notes ? `<div class="muted">${esc(p.notes)}</div>` : ''}</li>${kids}`;
  };
  return `<details open class="section"><summary>研究计划</summary><ul class="plan">${top.map((p) => row(p, 0)).join('')}</ul></details>`;
}

function renderContexts(trajectory: Trajectory): string {
  const contexts = trajectory.contexts;
  if (!contexts.length) return '';
  const byAgent = new Map<string, LiveContext>();
  for (const c of contexts) {
    const prev = byAgent.get(c.agent);
    if (!prev || c.run_index >= prev.run_index) byAgent.set(c.agent, c);
  }
  const sections = [...byAgent.values()]
    .map((c) => {
      const msgs = c.messages
        .map((m) => `<div class="ctx-msg"><span class="role">${esc(m.role)}</span>${renderBlocks(m.blocks)}</div>`)
        .join('');
      return `<details class="worker"><summary>${esc(c.agent)} #${c.run_index} <span class="badge">${tokenLabel(c.token_estimate)} tok</span></summary><div class="worker-body">${msgs}</div></details>`;
    })
    .join('');
  return `<details class="section"><summary>上下文窗口 · ${tokenLabel(trajectory.context_tokens)} tokens（所有 LLM 已占用）</summary>${sections}</details>`;
}

const STATUS_LABEL: Record<string, string> = {
  completed: '已完成',
  running: '运行中',
  pending: '排队中',
  failed: '失败',
  cancelled: '已停止',
  paused: '已暂停',
};

export function generateShareHTML({ task, trajectory }: { task: Task; trajectory: Trajectory }): string {
  const finalAnswer = stripThink(trajectory.final_answer || '');
  const summary = stripThink(trajectory.summary || '');
  const showFinal = finalAnswer && finalAnswer !== summary;
  const turnsHtml = trajectory.turns.map(renderTurn).join('');

  const conclusion =
    (showFinal ? `<div class="prose">${md(finalAnswer)}</div>` : '') +
    (summary ? `<div class="prose">${md(summary)}</div>` : '');

  return `<!DOCTYPE html>
<html lang="zh">
<head>
<meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>EulerFlow · ${esc(task.task_description.slice(0, 60))}</title>
<style>
${katexCss}
</style>
<style>
  :root { --ink:#27231f; --blue:#405b68; --sage:#6f8b6f; --copper:#c66a42; --paper:#f7f1e6; }
  * { box-sizing: border-box; }
  body { margin:0; background:var(--paper); color:var(--ink); font-family: ui-sans-serif, system-ui, "Segoe UI", sans-serif; line-height:1.6; }
  .wrap { max-width: 820px; margin: 0 auto; padding: 32px 20px 80px; }
  header { display:flex; align-items:center; gap:12px; margin-bottom:8px; }
  header h1 { font-size:20px; margin:0; }
  .status { font-size:12px; padding:2px 10px; border-radius:999px; background:#e6edf0; color:var(--blue); }
  .question { background:#fff; border:1px solid #e0d6c8; border-radius:10px; padding:12px 16px; margin:12px 0 24px; }
  .conclusion { background:#eef4ef; border:1px solid #c7d4cb; border-radius:10px; padding:16px; margin:16px 0; }
  .turn { display:flex; flex-direction:column; gap:10px; padding:14px 0; border-top:1px solid #e7ddcf; }
  .prose :first-child { margin-top:0; } .prose :last-child { margin-bottom:0; }
  .prose pre, pre { background:#fff; border:1px solid #e0d6c8; border-radius:8px; padding:10px; overflow:auto; font-size:12px; white-space:pre-wrap; word-break:break-word; }
  pre.err { background:#fff4ee; border-color:#e3b9a4; color:#9d4d2d; }
  .tool { color:var(--ink); } .tool-action { color:var(--blue); font-weight:500; }
  .tool-details, .think, .worker, .section { margin:4px 0; }
  details summary { cursor:pointer; color:var(--blue); font-size:14px; padding:6px 0; }
  .worker { border:1px solid #e0d6c8; border-radius:10px; background:#fbf7ef; padding:6px 12px; }
  .worker-body { padding:8px 0; display:flex; flex-direction:column; gap:10px; }
  .badge { font-size:11px; padding:1px 8px; border-radius:999px; background:#eee8dc; color:#7d746a; }
  .section { border-top:1px solid #e7ddcf; margin-top:18px; padding-top:8px; }
  .plan { list-style:none; padding-left:0; } .plan li { padding:3px 0; font-size:14px; }
  .mark { color:var(--sage); margin-right:4px; }
  .search { display:flex; flex-direction:column; gap:8px; margin:6px 0; }
  .answerbox { background:#eef4ef; border:1px solid #c7d4cb; border-radius:8px; padding:8px 12px; }
  .kg { background:#fff; border:1px solid #e0d6c8; border-radius:8px; padding:8px 12px; }
  .kg p { margin:4px 0 0; font-size:13px; color:#6f665d; }
  .hits { display:flex; flex-direction:column; gap:6px; }
  .hit { display:block; background:#fff; border:1px solid #e7ddcf; border-radius:8px; padding:6px 10px; text-decoration:none; }
  .hit:hover { border-color:var(--sage); }
  .hit-meta { display:flex; align-items:center; gap:6px; font-size:11px; color:#9a948c; }
  .hit-title { color:var(--blue); font-weight:500; font-size:14px; margin-top:2px; }
  .hit-snippet { color:#6f665d; font-size:12px; margin-top:2px; }
  .read { border:1px solid #e0d6c8; border-radius:8px; background:#fff; overflow:hidden; margin:6px 0; }
  .read-head { display:flex; align-items:center; gap:8px; padding:6px 10px; background:#fbf7ef; border-bottom:1px solid #eee3d5; font-size:12px; }
  .read-body { padding:8px 12px; }
  .favicon { width:16px; height:16px; border-radius:3px; }
  .muted { color:#8a8176; font-size:12px; }
  .ctx-msg { padding:8px 0; border-top:1px dashed #e7ddcf; display:flex; flex-direction:column; gap:6px; }
  .role { display:inline-block; font-size:10px; text-transform:uppercase; background:#eee8dc; color:#7d746a; border-radius:4px; padding:1px 6px; width:fit-content; }
  a { color: var(--blue); }
  sup.cite { font-size:0.75em; line-height:0; }
  sup.cite a { color:var(--blue); text-decoration:none; padding:0 1px; }
  sup.cite a:hover { text-decoration:underline; }
  [id^="ref-"] { scroll-margin-top:16px; }
  .katex-display { overflow-x:auto; overflow-y:hidden; padding:2px 0; }
</style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>欧拉 · EulerFlow</h1>
      <span class="status">${STATUS_LABEL[task.status] ?? task.status}</span>
    </header>
    <div class="question">${md(task.task_description)}</div>

    ${conclusion ? `<div class="conclusion"><div class="muted">研究结论</div>${conclusion}</div>` : ''}

    ${turnsHtml ? `<details open class="section"><summary>推理轨迹</summary>${turnsHtml}</details>` : ''}

    ${renderPlan(trajectory.plan)}

    ${renderContexts(trajectory)}
  </div>
</body>
</html>`;
}

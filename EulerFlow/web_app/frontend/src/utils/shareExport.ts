import type { Task, TaskStatusUpdate, PlanItem, TaskLogData, StepLog } from '../types/task';

interface ParsedContent {
  thinking: string | null;
  toolCalls: Array<{ name: string; args: string; result?: string }>;
  text: string;
}

function parseContent(content: string): ParsedContent {
  let thinking: string | null = null;
  const toolCalls: Array<{ name: string; args: string; result?: string }> = [];
  let text = content;

  const completeThinkMatch = text.match(/<think>([\s\S]*?)<\/think>/i);
  if (completeThinkMatch) {
    thinking = completeThinkMatch[1].trim();
    text = text.replace(/<think>[\s\S]*?<\/think>/gi, '').trim();
  } else {
    const incompleteThinkMatch = text.match(/^<think>([\s\S]*)$/i);
    if (incompleteThinkMatch) {
      thinking = incompleteThinkMatch[1].trim();
      text = '';
    } else {
      const partialThinkMatch = text.match(/<think>([\s\S]*)$/i);
      if (partialThinkMatch) {
        thinking = partialThinkMatch[1].trim();
        text = text.replace(/<think>[\s\S]*$/i, '').trim();
      }
    }
  }

  // Complete MCP tool calls (with server_name)
  const mcpToolRegex = /<use_mcp_tool[^>]*>\s*<server_name[^>]*>(.*?)<\/server_name>\s*<tool_name[^>]*>(.*?)<\/tool_name>\s*<arguments[^>]*>\s*([\s\S]*?)\s*<\/arguments>\s*<\/use_mcp_tool>/gi;
  let match: RegExpExecArray | null;
  while ((match = mcpToolRegex.exec(text)) !== null) {
    const serverName = match[1].trim();
    const toolName = match[2].trim();
    toolCalls.push({ name: serverName ? `${serverName} → ${toolName}` : toolName, args: match[3].trim() });
  }
  text = text.replace(/<use_mcp_tool[^>]*>[\s\S]*?<\/use_mcp_tool>/gi, '').trim();

  // Complete MCP tool calls (without server_name — format from agentContentToString)
  const mcpNoServerRegex = /<use_mcp_tool[^>]*>\s*<tool_name[^>]*>(.*?)<\/tool_name>\s*<arguments[^>]*>\s*([\s\S]*?)\s*<\/arguments>\s*<\/use_mcp_tool>/gi;
  while ((match = mcpNoServerRegex.exec(text)) !== null) {
    toolCalls.push({ name: match[1].trim(), args: match[2].trim() });
  }
  text = text.replace(/<use_mcp_tool[^>]*>[\s\S]*?<\/use_mcp_tool>/gi, '').trim();

  // Incomplete / streaming MCP tool calls
  const incompleteMcpRegex = /<use_mcp_tool[^>]*>\s*(?:<server_name[^>]*>(.*?)<\/server_name>)?\s*(?:<tool_name[^>]*>(.*?)<\/tool_name>)?\s*(?:<arguments[^>]*>\s*([\s\S]*))?$/gi;
  while ((match = incompleteMcpRegex.exec(text)) !== null) {
    const serverName = match[1]?.trim() || '';
    const toolName = match[2]?.trim() || 'pending...';
    const args = match[3]?.trim() || '';
    if (serverName || toolName !== 'pending...') {
      toolCalls.push({ name: serverName ? `${serverName} → ${toolName}` : toolName, args: args || '(loading...)' });
    }
  }
  text = text.replace(/<use_mcp_tool[^>]*>[\s\S]*$/gi, '').trim();

  return { thinking, toolCalls, text };
}

function esc(str: string): string {
  return str.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;').replace(/'/g, '&#39;');
}

// ── Search result chips ──────────────────────────────────────────────────────
// Mirrors SmartTextContent + ToolCallDisplay result section in App.tsx

type SearchItem = { title?: string; link?: string; url?: string; snippet?: string; favicon?: string };

function renderSearchChipsHtml(results: SearchItem[], remainingText: string, mdStore: Record<string, string>, idx: number): string {
  let html = '';

  if (remainingText) {
    const remId = `smart_rem_${idx}`;
    mdStore[remId] = remainingText;
    html += `<div class="prose" data-md-id="${remId}"><pre style="white-space:pre-wrap;font-family:inherit">${esc(remainingText)}</pre></div>`;
  }

  const GLOBE_SVG = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" style="color:#9ca3af;flex-shrink:0"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>`;
  const LIST_SVG = `<svg xmlns="http://www.w3.org/2000/svg" width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="8" y1="6" x2="21" y2="6"/><line x1="8" y1="12" x2="21" y2="12"/><line x1="8" y1="18" x2="21" y2="18"/><line x1="3" y1="6" x2="3.01" y2="6"/><line x1="3" y1="12" x2="3.01" y2="12"/><line x1="3" y1="18" x2="3.01" y2="18"/></svg>`;

  html += `<div class="search-results">`;
  html += `<div style="display:flex;align-items:center;gap:6px;font-size:12px;color:#6b7280;margin-bottom:6px">${LIST_SVG} Found ${results.length} results</div>`;
  html += `<div style="display:flex;flex-direction:column;gap:6px">`;

  for (const item of results.slice(0, 10)) {
    const url = item.link || item.url || '';
    const title = item.title || url;
    const snippet = item.snippet || title;
    let faviconHtml = GLOBE_SVG;
    if (url) {
      try {
        const domain = new URL(url).hostname;
        faviconHtml = `<img src="https://www.google.com/s2/favicons?domain=${domain}&sz=32" width="16" height="16" style="border-radius:50%;background:#f1f5f9;flex-shrink:0" onerror="this.style.display='none'" alt="">`;
      } catch { /* invalid url */ }
    }
    html += `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer"
      style="display:flex;max-width:100%;align-items:center;gap:8px;padding:4px 8px;background:#f3f4f6;border-radius:16px;font-size:13px;color:#6b7280;text-decoration:none;overflow:hidden"
      title="${esc(snippet)}">${faviconHtml}<span style="overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:1">${esc(title)}</span></a>`;
  }

  html += `</div></div>`;
  return html;
}

// Mirrors SmartTextContent in App.tsx: detects search JSON → chips, else markdown
function renderSmartContentHtml(content: string, mdStore: Record<string, string>, idx: number): string {
  const trimmed = content.trim();
  if (!trimmed) return '';

  // Primary: {"organic": [...]}
  const jsonMatch = trimmed.match(/\{[\s\S]*"organic"[\s\S]*\}/);
  if (jsonMatch) {
    try {
      const parsed = JSON.parse(jsonMatch[0]);
      if (parsed.organic && Array.isArray(parsed.organic)) {
        const remaining = trimmed.replace(jsonMatch[0], '').trim();
        return renderSearchChipsHtml(parsed.organic, remaining, mdStore, idx);
      }
    } catch { /* fall through */ }
  }

  // Alt: organic_results or results
  const altMatch = trimmed.match(/\{[\s\S]*"organic_results"[\s\S]*\}/) || trimmed.match(/\{[\s\S]*"results"[\s\S]*\}/);
  if (altMatch) {
    try {
      const parsed = JSON.parse(altMatch[0]);
      const results = parsed.organic_results || parsed.results;
      if (Array.isArray(results)) {
        const remaining = trimmed.replace(altMatch[0], '').trim();
        return renderSearchChipsHtml(results, remaining, mdStore, idx);
      }
    } catch { /* fall through */ }
  }

  // Array with link/url items
  try {
    const parsed = JSON.parse(trimmed);
    if (Array.isArray(parsed) && parsed.length > 0 && (parsed[0].link || parsed[0].url)) {
      return renderSearchChipsHtml(parsed, '', mdStore, idx);
    }
  } catch { /* fall through */ }

  // Not search results → render as markdown
  const textId = `user_msg_${idx}`;
  mdStore[textId] = trimmed;
  return `<div class="prose" data-md-id="${textId}"><pre style="white-space:pre-wrap;font-family:inherit">${esc(trimmed)}</pre></div>`;
}

// ── Plan panel ───────────────────────────────────────────────────────────────

function renderPlanHtml(items: PlanItem[]): string {
  if (items.length === 0) return '<p style="color:#9ca3af;font-size:12px;padding:16px">No plan data available.</p>';

  const topLevel = items.filter(i => !i.parent_id);
  const byParent: Record<string, PlanItem[]> = {};
  for (const item of items) {
    if (item.parent_id) {
      byParent[item.parent_id] = byParent[item.parent_id] ?? [];
      byParent[item.parent_id].push(item);
    }
  }

  const doneCount = items.filter(i => i.status === 'done').length;
  const activeCount = items.filter(i => i.status === 'in_progress').length;
  const pendingCount = items.filter(i => i.status === 'pending').length;

  function renderItem(item: PlanItem, depth: number): string {
    const children = byParent[item.id] ?? [];
    const pl = depth === 0 ? 16 : depth === 1 ? 28 : 40;
    const isCancelled = item.status === 'cancelled';
    const isActive = item.status === 'in_progress';

    const statusIcons: Record<string, string> = {
      done: '<span style="color:#22c55e;font-size:13px">✓</span>',
      in_progress: '<span style="color:#3b82f6;font-size:13px">⟳</span>',
      cancelled: '<span style="color:#d1d5db;font-size:13px">✕</span>',
      pending: '<span style="color:#d1d5db;font-size:13px">○</span>',
    };

    let html = `<div style="padding:6px 12px 6px ${pl}px;border-bottom:1px solid #f9fafb;${isCancelled ? 'opacity:0.4;' : ''}">`;
    html += `<div style="display:flex;gap:8px;align-items:flex-start">`;
    html += `<span style="flex-shrink:0;margin-top:1px">${statusIcons[item.status] ?? statusIcons.pending}</span>`;
    html += `<span style="font-size:12px;line-height:1.5;color:${isActive ? '#1d4ed8' : '#1f2937'};${isActive ? 'font-weight:500;' : ''}${isCancelled ? 'text-decoration:line-through;color:#9ca3af;' : ''}">${esc(item.description)}</span>`;
    html += '</div>';

    if (item.notes) {
      html += `<p style="margin:4px 0 0 ${pl - 8}px;font-size:11px;color:#9ca3af;line-height:1.4">${esc(item.notes)}</p>`;
    }
    if (children.length > 0) {
      html += `<div style="border-left:2px solid #e5e7eb;margin-left:${pl + 4}px;margin-top:4px">`;
      for (const child of children) html += renderItem(child, depth + 1);
      html += '</div>';
    }
    html += '</div>';
    return html;
  }

  let html = `<div style="display:flex;flex-wrap:wrap;gap:6px;padding:8px 16px;border-bottom:1px solid #f3f4f6">`;
  if (doneCount > 0) html += `<span style="font-size:11px;padding:2px 8px;border-radius:999px;background:#dcfce7;color:#15803d">${doneCount} done</span>`;
  if (activeCount > 0) html += `<span style="font-size:11px;padding:2px 8px;border-radius:999px;background:#dbeafe;color:#1d4ed8">${activeCount} active</span>`;
  if (pendingCount > 0) html += `<span style="font-size:11px;padding:2px 8px;border-radius:999px;background:#f3f4f6;color:#6b7280">${pendingCount} pending</span>`;
  html += '</div>';

  for (const item of topLevel) html += renderItem(item, 0);
  return html;
}

// ── Tool call block ──────────────────────────────────────────────────────────
// Mirrors ToolCallDisplay in App.tsx

function renderToolCallHtml(tool: { name: string; args: string; result?: string }): string {
  const toolName = tool.name.toLowerCase();
  let iconSvg = '', action = tool.name, detail = '';
  let args: Record<string, unknown> = {};
  try { args = JSON.parse(tool.args); } catch { /* ignore */ }

  const SEARCH_SVG = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#3b82f6" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>`;
  const GLOBE_SVG  = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#22c55e" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="2" y1="12" x2="22" y2="12"/><path d="M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/></svg>`;
  const CODE_SVG   = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#a855f7" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>`;
  const BULB_SVG   = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#eab308" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="9" y1="18" x2="15" y2="18"/><line x1="10" y1="22" x2="14" y2="22"/><path d="M15.09 14c.18-.98.65-1.74 1.41-2.5A4.65 4.65 0 0 0 18 8 6 6 0 0 0 6 8c0 1 .23 2.23 1.5 3.5A4.61 4.61 0 0 1 8.91 14"/></svg>`;
  const WRENCH_SVG = `<svg xmlns="http://www.w3.org/2000/svg" width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="#6b7280" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.7 6.3a1 1 0 0 0 0 1.4l1.6 1.6a1 1 0 0 0 1.4 0l3.77-3.77a6 6 0 0 1-7.94 7.94l-6.91 6.91a2.12 2.12 0 0 1-3-3l6.91-6.91a6 6 0 0 1 7.94-7.94l-3.76 3.76z"/></svg>`;

  if (toolName.includes('search') || toolName.includes('google')) {
    iconSvg = SEARCH_SVG; action = 'Searching for';
    const q = String(args.query || args.search_query || args.q || '');
    detail = q ? `"${esc(q)}"` : '';
  } else if (toolName.includes('scrape') || toolName.includes('read') || toolName.includes('fetch') || toolName.includes('browse')) {
    iconSvg = GLOBE_SVG; action = 'Reading';
    const url = String(args.url || args.webpage_url || args.link || '');
    detail = url ? `<a href="${esc(url)}" target="_blank" style="color:#2563eb;word-break:break-all">"${esc(url)}"</a>` : '';
  } else if (toolName.includes('python') || toolName.includes('code') || toolName.includes('execute')) {
    iconSvg = CODE_SVG; action = 'Running code';
  } else if (toolName.includes('reason')) {
    iconSvg = BULB_SVG; action = 'Reasoning';
  } else {
    iconSvg = WRENCH_SVG;
  }

  let html = `<div style="margin:8px 0">`;
  html += `<div style="display:flex;align-items:flex-start;gap:8px">${iconSvg}<span style="color:#374151">${esc(action)}${detail ? ' ' + detail : ''}</span></div>`;
  html += `</div>`;
  return html;
}

// ── Single message block ─────────────────────────────────────────────────────
// renderMessageHtml mirrors MessageBubble (assistant) + CompletedView user rendering

function renderMessageHtml(msg: { role: string; content: string }, mdStore: Record<string, string>, idx: number): string {
  if (msg.role === 'user') {
    const smartHtml = renderSmartContentHtml(msg.content, mdStore, idx);
    if (!smartHtml) return '';
    // Subtle left-border container, mirrors pl-2 border-l-2 border-gray-100 in CompletedView
    return `<div style="padding-left:8px;border-left:2px solid #f3f4f6">${smartHtml}</div>`;
  }

  const parsed = parseContent(msg.content);
  const hasContent = parsed.thinking || parsed.toolCalls.length > 0 || parsed.text;
  if (!hasContent) return '';

  let inner = '';

  if (parsed.thinking) {
    const thinkId = `think_${idx}`;
    inner += `
      <details class="thinking-block">
        <summary style="padding:8px 12px;font-size:13px;font-weight:500;color:#374151;cursor:pointer;display:flex;align-items:center;gap:8px;list-style:none;background:#fafafa;border-radius:8px 8px 0 0">
          <span>🧠 Thinking</span>
        </summary>
        <div style="padding:8px 12px;border-top:1px solid #e5e7eb;font-size:13px;color:#374151;white-space:pre-wrap;word-break:break-word;background:white;border-radius:0 0 8px 8px;max-height:300px;overflow-y:auto" data-raw-id="${thinkId}"><pre style="white-space:pre-wrap;font-family:inherit;font-size:12px">${esc(parsed.thinking)}</pre></div>
      </details>`;
    mdStore[thinkId] = parsed.thinking;
  }

  for (let i = 0; i < parsed.toolCalls.length; i++) {
    inner += renderToolCallHtml(parsed.toolCalls[i]);
  }

  if (parsed.text) {
    const textId = `msg_${idx}_text`;
    mdStore[textId] = parsed.text;
    inner += `<div class="prose" data-md-id="${textId}"><pre style="white-space:pre-wrap;font-family:inherit">${esc(parsed.text)}</pre></div>`;
  }

  return `
    <div style="display:flex;gap:16px">
      <div class="avatar" style="background:#3b82f6;color:white;font-size:11px">AI</div>
      <div style="flex:1;min-width:0;display:flex;flex-direction:column;gap:8px">${inner}</div>
    </div>`;
}

// ── Debug panel ──────────────────────────────────────────────────────────────
// Mirrors DebugPanel.tsx: Timeline / Messages / Raw JSON tabs

function renderDebugHtml(logData: TaskLogData): string {
  const meta = logData.task_meta;
  const stepLogs: StepLog[] = logData.step_logs ?? [];
  const agentStates = logData.agent_states ?? {};

  function relTime(ts: string): string {
    if (!meta.start_time) return ts.slice(11, 19);
    const diff = new Date(ts).getTime() - new Date(meta.start_time).getTime();
    if (diff < 0) return '+0ms';
    if (diff < 1000) return `+${diff}ms`;
    return `+${(diff / 1000).toFixed(2)}s`;
  }

  const typeColors: Record<string, string> = {
    span_start: 'background:#f3f4f6;color:#6b7280',
    span_end: 'background:#f3f4f6;color:#9ca3af',
    log_debug: 'background:#f3f4f6;color:#6b7280',
    log_info: 'background:#dbeafe;color:#1d4ed8',
    log_warning: 'background:#fef9c3;color:#92400e',
    log_error: 'background:#fee2e2;color:#991b1b',
    tool_call: 'background:#f3e8ff;color:#6b21a8',
  };

  const typeLabels: Record<string, string> = {
    span_start: 'span↓', span_end: 'span↑', log_debug: 'DEBUG',
    log_info: 'INFO', log_warning: 'WARN', log_error: 'ERROR', tool_call: 'TOOL',
  };

  // Timeline (hidden span events by default, same as DebugPanel.tsx default)
  const visibleLogs = stepLogs.filter(l => l.type !== 'span_start' && l.type !== 'span_end');
  let timelineHtml = '<div style="font-family:monospace;font-size:12px">';
  for (const log of visibleLogs) {
    const { seq, ts, type, ...rest } = log;
    const colorStyle = typeColors[type] || 'background:#f3f4f6;color:#374151';
    const label = typeLabels[type] || type.toUpperCase();
    const preview = (rest.msg || rest.path || (rest.tool_name ? `${rest.server_name ? rest.server_name + ' → ' : ''}${rest.tool_name}` : '') || '');
    const extraJson = JSON.stringify(rest, null, 2);
    const detailId = `log_${seq}`;

    timelineHtml += `
      <div style="border-bottom:1px solid #f3f4f6">
        <div onclick="toggleDebugRow('${detailId}')" style="display:flex;align-items:center;gap:8px;padding:6px 12px;cursor:pointer">
          <span style="color:#d1d5db;min-width:28px;text-align:right">${seq}</span>
          <span style="color:#9ca3af;min-width:72px">${relTime(String(ts))}</span>
          <span style="font-size:11px;padding:1px 6px;border-radius:4px;${colorStyle}">${esc(label)}</span>
          <span style="color:#374151;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap">${esc(String(preview))}</span>
        </div>
        <pre id="${detailId}" style="display:none;margin:0 12px 8px;padding:8px;background:#f9fafb;border:1px solid #e5e7eb;border-radius:4px;font-size:11px;color:#374151;white-space:pre-wrap;overflow-x:auto;max-height:200px;overflow-y:auto">${esc(extraJson)}</pre>
      </div>`;
  }
  if (visibleLogs.length === 0) {
    timelineHtml += '<p style="padding:16px;color:#9ca3af;font-size:13px">No log entries (only span events recorded)</p>';
  }
  timelineHtml += '</div>';

  // Messages tab
  let messagesHtml = '<div style="padding:16px;display:flex;flex-direction:column;gap:16px">';
  for (const [agentName, stateEntry] of Object.entries(agentStates)) {
    const history = stateEntry.state?.message_history ?? [];
    messagesHtml += `<div>
      <div style="font-size:12px;font-weight:600;color:#6b7280;margin-bottom:8px">⚡ ${esc(agentName)} (${history.length} messages)</div>
      <div style="display:flex;flex-direction:column;gap:6px;margin-left:16px">`;

    for (const msg of history) {
      const isUser = msg.role === 'user';
      let textContent = '';
      if (typeof msg.content === 'string') textContent = msg.content;
      else if (Array.isArray(msg.content)) {
        textContent = (msg.content as Array<{ type?: string; text?: string; thinking?: string }>).map(item => {
          if (typeof item === 'string') return item;
          if (item.type === 'text') return item.text ?? '';
          if (item.type === 'thinking') return `<think>${item.thinking}</think>`;
          return '';
        }).join('\n');
      } else textContent = JSON.stringify(msg.content);

      const truncated = textContent.length > 2000 ? textContent.slice(0, 2000) + '\n…(truncated)' : textContent;
      messagesHtml += `<div style="border-radius:6px;padding:8px;background:${isUser ? '#f3f4f6' : '#eff6ff'}">
        <div style="font-size:11px;font-weight:600;color:${isUser ? '#6b7280' : '#2563eb'};margin-bottom:4px">${esc(String(msg.role))}</div>
        <pre style="font-size:11px;color:#374151;white-space:pre-wrap;font-family:monospace;overflow-x:auto;max-height:180px;overflow-y:auto;margin:0">${esc(truncated)}</pre>
      </div>`;
    }
    messagesHtml += '</div></div>';
  }
  if (Object.keys(agentStates).length === 0) {
    messagesHtml += '<p style="color:#9ca3af;font-size:13px">No agent state captured.</p>';
  }
  messagesHtml += '</div>';

  const rawJson = JSON.stringify(logData, null, 2);

  const durationMs = meta.start_time && meta.end_time
    ? new Date(meta.end_time).getTime() - new Date(meta.start_time).getTime()
    : null;
  const durationStr = durationMs !== null
    ? durationMs < 1000 ? `${durationMs}ms`
      : durationMs < 60000 ? `${(durationMs / 1000).toFixed(1)}s`
      : `${Math.floor(durationMs / 60000)}m ${Math.floor((durationMs % 60000) / 1000)}s`
    : '—';

  return `
    <div style="margin:24px;border:1px solid #e5e7eb;border-radius:12px;overflow:hidden">
      <div onclick="toggleSection('debug-body')" style="display:flex;align-items:center;gap:12px;padding:12px 16px;background:#f9fafb;cursor:pointer;border-bottom:1px solid #e5e7eb">
        <span style="font-size:16px">🐛</span>
        <span style="font-weight:600;color:#374151">Debug Log</span>
        <span style="font-size:12px;font-family:monospace;color:#9ca3af">${esc(meta.task_id || '')}</span>
        <span style="font-size:11px;padding:2px 8px;border-radius:999px;background:${meta.status === 'completed' ? '#dcfce7' : '#fee2e2'};color:${meta.status === 'completed' ? '#15803d' : '#991b1b'}">${esc(meta.status)}</span>
        ${meta.start_time ? `<span style="font-size:12px;color:#9ca3af">Start: ${meta.start_time.slice(0, 19).replace('T', ' ')} · Duration: ${durationStr}</span>` : ''}
        <span style="margin-left:auto;color:#9ca3af;font-size:12px">▼ click to expand</span>
      </div>

      <div id="debug-body" style="display:none">
        <div style="display:flex;gap:2px;padding:8px 16px;border-bottom:1px solid #e5e7eb;background:white">
          <button onclick="switchDebugTab('timeline')" id="dtab-timeline" class="dtab active-tab" style="padding:4px 12px;border:none;border-radius:6px;font-size:13px;cursor:pointer;background:#f3f4f6;color:#374151">
            Timeline (${visibleLogs.length})
          </button>
          <button onclick="switchDebugTab('messages')" id="dtab-messages" class="dtab" style="padding:4px 12px;border:none;border-radius:6px;font-size:13px;cursor:pointer;background:transparent;color:#9ca3af">
            Messages
          </button>
          <button onclick="switchDebugTab('raw')" id="dtab-raw" class="dtab" style="padding:4px 12px;border:none;border-radius:6px;font-size:13px;cursor:pointer;background:transparent;color:#9ca3af">
            Raw JSON
          </button>
        </div>

        <div id="dpanel-timeline" style="max-height:500px;overflow-y:auto">${timelineHtml}</div>
        <div id="dpanel-messages" style="display:none;max-height:500px;overflow-y:auto">${messagesHtml}</div>
        <div id="dpanel-raw" style="display:none">
          <pre style="padding:16px;font-size:11px;font-family:monospace;color:#374151;white-space:pre-wrap;overflow-x:auto;max-height:500px;overflow-y:auto;margin:0">${esc(rawJson)}</pre>
        </div>
      </div>
    </div>`;
}

// ── Inline JavaScript ────────────────────────────────────────────────────────

const INLINE_JS = `
<script>
function renderMd(text) {
  if (!text) return '';
  const lines = text.split('\\n');
  let html = '';
  let inCode = false, codeLines = [], codeLang = '';
  let inList = false;

  function closeList() {
    if (inList) { html += '</ul>'; inList = false; }
  }

  function escHtml(s) {
    return s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
  }

  function inlineMd(s) {
    s = escHtml(s);
    s = s.replace(/\`([^\`]+)\`/g, '<code style="background:#f3f4f6;padding:1px 5px;border-radius:4px;font-size:0.9em">$1</code>');
    s = s.replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>');
    s = s.replace(/\*(.+?)\*/g, '<em>$1</em>');
    s = s.replace(/\\[([^\\]]+)\\]\\(([^)]+)\\)/g, '<a href="$2" target="_blank" style="color:#2563eb">$1</a>');
    return s;
  }

  for (let i = 0; i < lines.length; i++) {
    const line = lines[i];
    if (line.startsWith('\`\`\`')) {
      if (inCode) {
        html += '<pre style="background:#1e1e2e;color:#cdd6f4;padding:12px 16px;border-radius:8px;overflow-x:auto;font-size:12px;line-height:1.5;margin:8px 0"><code>' + escHtml(codeLines.join('\\n')) + '</code></pre>';
        inCode = false; codeLines = []; codeLang = '';
      } else {
        closeList();
        inCode = true;
        codeLang = line.slice(3).trim();
      }
      continue;
    }
    if (inCode) { codeLines.push(line); continue; }

    if (/^#{1,6} /.test(line)) {
      closeList();
      const m = line.match(/^(#{1,6}) (.*)/);
      const lvl = m[1].length;
      const sizes = ['1.6em','1.4em','1.2em','1.1em','1em','1em'];
      html += \`<h\${lvl} style="font-size:\${sizes[lvl-1]};font-weight:600;margin:16px 0 8px;color:#111827">\${inlineMd(m[2])}</h\${lvl}>\`;
      continue;
    }

    if (/^[-*] /.test(line)) {
      if (!inList) { html += '<ul style="margin:8px 0 8px 20px;display:flex;flex-direction:column;gap:4px">'; inList = true; }
      html += '<li style="color:#374151">' + inlineMd(line.slice(2)) + '</li>';
      continue;
    }

    if (/^\\d+\\. /.test(line)) {
      closeList();
      html += '<p style="color:#374151;margin:4px 0">' + inlineMd(line) + '</p>';
      continue;
    }

    closeList();
    if (line.trim() === '') {
      html += '<br>';
    } else {
      html += '<p style="color:#374151;margin:4px 0;line-height:1.7">' + inlineMd(line) + '</p>';
    }
  }
  closeList();
  if (inCode && codeLines.length > 0) {
    html += '<pre style="background:#1e1e2e;color:#cdd6f4;padding:12px 16px;border-radius:8px;overflow-x:auto;font-size:12px"><code>' + escHtml(codeLines.join('\\n')) + '</code></pre>';
  }
  return html;
}

window.addEventListener('DOMContentLoaded', function() {
  var mdData = JSON.parse(document.getElementById('md-data').textContent);
  document.querySelectorAll('[data-md-id]').forEach(function(el) {
    var id = el.getAttribute('data-md-id');
    if (id && mdData[id]) el.innerHTML = renderMd(mdData[id]);
  });
});

function toggleSection(id) {
  var el = document.getElementById(id);
  if (el) el.style.display = el.style.display === 'none' ? 'block' : 'none';
}

function toggleDebugRow(id) {
  var el = document.getElementById(id);
  if (el) el.style.display = el.style.display === 'none' ? 'block' : 'none';
}

function switchDebugTab(name) {
  ['timeline','messages','raw'].forEach(function(t) {
    var panel = document.getElementById('dpanel-' + t);
    var tab = document.getElementById('dtab-' + t);
    if (panel) panel.style.display = t === name ? 'block' : 'none';
    if (tab) {
      tab.style.background = t === name ? '#f3f4f6' : 'transparent';
      tab.style.color = t === name ? '#374151' : '#9ca3af';
    }
  });
}
<\/script>`;

// ── Public API ───────────────────────────────────────────────────────────────

export interface ShareData {
  task: Task;
  messages: Array<{ role: string; content: string }>;
  currentStatus: TaskStatusUpdate | Task | null | undefined;
  planItems: PlanItem[];
  logData?: TaskLogData | null;
}

export function generateShareHTML(data: ShareData): string {
  const { task, messages, currentStatus, planItems, logData } = data;
  const mdStore: Record<string, string> = {};

  const statusColors: Record<string, string> = {
    completed:   'background:#dcfce7;color:#15803d',
    running:     'background:#dbeafe;color:#1d4ed8',
    failed:      'background:#fee2e2;color:#991b1b',
    cancelled:   'background:#f3f4f6;color:#6b7280',
    paused:      'background:#fef9c3;color:#92400e',
    pending:     'background:#f3f4f6;color:#6b7280',
  };

  const status = (currentStatus as Task)?.status ?? task.status;
  const statusStyle = statusColors[status] || statusColors.pending;

  // ── Conversation HTML ──────────────────────────────────────────────────────

  let convHtml = '';

  // Initial user question (MessageBubble role="user")
  const userMsgId = 'user_question';
  mdStore[userMsgId] = task.task_description;
  convHtml += `
    <div style="display:flex;gap:16px">
      <div class="avatar" style="background:#374151">U</div>
      <div style="flex:1;min-width:0">
        <div class="prose" data-md-id="${userMsgId}"><pre style="white-space:pre-wrap;font-family:inherit">${esc(task.task_description)}</pre></div>
        ${task.file_info ? `<div style="display:inline-flex;align-items:center;gap:6px;padding:4px 10px;background:#f3f4f6;border:1px solid #e5e7eb;border-radius:8px;margin-top:8px"><span>📎</span><span style="font-size:13px;color:#374151">${esc(task.file_info.file_name)}</span><span style="font-size:11px;color:#9ca3af">(${esc(task.file_info.file_type)})</span></div>` : ''}
      </div>
    </div>`;

  // All messages — skip the first user message (task description, already shown above)
  // For completed tasks, messages come from extractMessagesFromAgentStates which includes
  // the initial user prompt as messages[0]. All subsequent messages are rendered in order,
  // including user tool-result turns (which show search chips via renderSmartContentHtml).
  let firstUserSkipped = false;
  for (let i = 0; i < messages.length; i++) {
    const msg = messages[i];
    if (msg.role === 'user' && !firstUserSkipped) {
      firstUserSkipped = true;
      continue;
    }
    convHtml += renderMessageHtml(msg, mdStore, i);
  }

  // Final answer / summary (completed or paused)
  if (status === 'completed' || status === 'paused') {
    const finalAnswer = (currentStatus as Task)?.final_answer;
    const summary = (currentStatus as Task)?.summary;

    if (finalAnswer || summary) {
      convHtml += `<div style="display:flex;align-items:center;justify-content:center;gap:8px;padding:8px 16px;background:#f0fdf4;border:1px solid #bbf7d0;border-radius:8px;font-size:13px;font-weight:500;color:#15803d">✅ Summary</div>`;

      if (finalAnswer) {
        const faId = 'final_answer';
        const parsed = parseContent(finalAnswer);
        mdStore[faId] = parsed.text || finalAnswer;
        convHtml += `<div class="prose" data-md-id="${faId}"><pre style="white-space:pre-wrap;font-family:inherit">${esc(parsed.text || finalAnswer)}</pre></div>`;
      }
      if (summary) {
        const sumId = 'summary';
        const parsed = parseContent(summary);
        mdStore[sumId] = parsed.text || summary;
        convHtml += `<div class="prose" data-md-id="${sumId}" style="margin-top:12px"><pre style="white-space:pre-wrap;font-family:inherit">${esc(parsed.text || summary)}</pre></div>`;
      }
    }
  }

  if (status === 'failed' && (currentStatus as Task)?.error_message) {
    convHtml += `
      <div style="display:flex;gap:16px">
        <div class="avatar" style="background:#ef4444">!</div>
        <div style="background:#fef2f2;border:1px solid #fecaca;border-radius:8px;padding:16px;flex:1">
          <p style="color:#b91c1c;font-weight:600;margin-bottom:8px">Error</p>
          <pre style="font-size:12px;color:#dc2626;white-space:pre-wrap;font-family:monospace">${esc((currentStatus as Task).error_message || '')}</pre>
        </div>
      </div>`;
  }

  if (status === 'cancelled') {
    convHtml += `
      <div style="background:#f3f4f6;border:1px solid #e5e7eb;border-radius:8px;padding:16px;color:#6b7280">
        Task was stopped.
      </div>`;
  }

  const planHtml = renderPlanHtml(planItems);
  const debugHtml = logData ? renderDebugHtml(logData) : '';
  const exportTime = new Date().toLocaleString();
  const pageTitle = task.task_description.length > 60 ? task.task_description.slice(0, 60) + '…' : task.task_description;

  return `<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>MiroFlow — ${esc(pageTitle)}</title>
  <style>
    * { box-sizing: border-box; margin: 0; padding: 0; }
    body { font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif; background: #f9fafb; color: #111827; line-height: 1.5; }
    .avatar { width: 32px; height: 32px; border-radius: 50%; display: flex; align-items: center; justify-content: center; flex-shrink: 0; font-size: 12px; font-weight: 600; color: white; }
    .thinking-block { border: 1px solid #e5e7eb; border-radius: 8px; overflow: hidden; }
    .thinking-block summary::-webkit-details-marker { display: none; }
    .prose { font-size: 14px; line-height: 1.7; color: #374151; }
    .prose pre { background: #f3f4f6; padding: 12px; border-radius: 6px; overflow-x: auto; font-size: 12px; }
    .prose code { background: #f3f4f6; padding: 1px 5px; border-radius: 4px; font-size: 0.9em; }
    .prose a { color: #2563eb; }
    .search-results { margin: 4px 0; }
    @media (max-width: 768px) { .plan-panel { display: none; } }
  </style>
</head>
<body>
  <!-- Header -->
  <header style="position:sticky;top:0;z-index:10;background:white;border-bottom:1px solid #e5e7eb;padding:10px 24px;display:flex;align-items:center;gap:12px;box-shadow:0 1px 3px rgba(0,0,0,0.05)">
    <span style="font-size:18px">🤖</span>
    <span style="font-weight:700;color:#1d4ed8;font-size:15px">MiroFlow</span>
    <span style="color:#d1d5db">|</span>
    <span style="font-size:13px;color:#374151;flex:1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap" title="${esc(task.task_description)}">${esc(pageTitle)}</span>
    <span style="font-size:11px;padding:2px 10px;border-radius:999px;${statusStyle};flex-shrink:0">${esc(status)}</span>
    <span style="font-size:11px;color:#9ca3af;flex-shrink:0">Exported ${esc(exportTime)}</span>
  </header>

  <!-- Main layout: conversation + plan panel side by side, matching webapp -->
  <div style="display:flex;height:calc(100vh - 53px);overflow:hidden">

    <!-- Conversation area -->
    <div style="flex:1;overflow-y:auto;background:#f9fafb;padding:24px">
      <div style="max-width:768px;margin:0 auto;display:flex;flex-direction:column;gap:24px">
        ${convHtml}
      </div>
    </div>

    <!-- Plan panel (right side, matches PlanPanel width in webapp) -->
    <div class="plan-panel" style="width:288px;flex-shrink:0;background:white;border-left:1px solid #e5e7eb;overflow-y:auto">
      <div style="display:flex;align-items:center;gap:8px;padding:12px 16px;border-bottom:1px solid #f3f4f6;background:#f9fafb;position:sticky;top:0;z-index:5">
        <span>📋</span>
        <span style="font-size:13px;font-weight:600;color:#374151">Research Plan</span>
      </div>
      ${planHtml}
    </div>
  </div>

  <!-- Debug panel (below main layout, collapsible — mirrors DebugPanel.tsx) -->
  ${debugHtml}

  <!-- Markdown data store (referenced by data-md-id attributes) -->
  <script type="application/json" id="md-data">${JSON.stringify(mdStore)}<\/script>

  ${INLINE_JS}
</body>
</html>`;
}

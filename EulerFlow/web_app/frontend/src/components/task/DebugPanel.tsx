import { useState, useEffect } from 'react';
import { X, RefreshCw, ChevronRight, ChevronDown, Clock, Zap, AlertCircle, Info, Bug } from 'lucide-react';
import type { TaskLogData, StepLog } from '../../types/task';
import { getTaskLogs } from '../../api/tasks';

interface DebugPanelProps {
  taskId: string;
  isRunning: boolean;
  onClose?: () => void;
  /** When true, render inside a dock (no fixed overlay, no close button). */
  inline?: boolean;
}

type Tab = 'timeline' | 'messages' | 'raw';

const TYPE_CONFIG: Record<string, { label: string; color: string }> = {
  span_start:  { label: 'span↓',    color: 'bg-gray-100 text-gray-500' },
  span_end:    { label: 'span↑',    color: 'bg-gray-100 text-gray-400' },
  log_debug:   { label: 'DEBUG',    color: 'bg-gray-100 text-gray-500' },
  log_info:    { label: 'INFO',     color: 'bg-blue-100 text-blue-700' },
  log_warning: { label: 'WARN',     color: 'bg-yellow-100 text-yellow-700' },
  log_error:   { label: 'ERROR',    color: 'bg-red-100 text-red-700' },
  tool_call:   { label: 'TOOL',     color: 'bg-purple-100 text-purple-700' },
};

function typeCfg(type: string) {
  return TYPE_CONFIG[type] ?? { label: type.toUpperCase(), color: 'bg-gray-100 text-gray-600' };
}

function relTime(ts: string, startTs?: string): string {
  if (!startTs) return ts.slice(11, 23); // HH:MM:SS.mmm
  const diff = new Date(ts).getTime() - new Date(startTs).getTime();
  if (diff < 0) return '+0ms';
  if (diff < 1000) return `+${diff}ms`;
  return `+${(diff / 1000).toFixed(2)}s`;
}

function StepLogRow({ log, startTs }: { log: StepLog; startTs?: string }) {
  const [open, setOpen] = useState(false);
  const cfg = typeCfg(log.type);
  const { seq, ts, type, ...rest } = log;

  const hasExtra = Object.keys(rest).length > 0;
  const isSpan = type === 'span_start' || type === 'span_end';

  // Don't expand-by-default for span events — they're usually noise
  const previewText = (() => {
    if (rest.msg) return String(rest.msg);
    if (rest.path) return String(rest.path);
    if (rest.tool_name) return `${rest.server_name ? `${rest.server_name} → ` : ''}${rest.tool_name}`;
    return null;
  })();

  return (
    <div className={`border-b border-gray-100 last:border-0 ${isSpan ? 'opacity-50' : ''}`}>
      <button
        onClick={() => hasExtra && setOpen(o => !o)}
        className={`w-full flex items-center gap-2 px-3 py-1.5 text-left hover:bg-gray-50 transition-colors ${hasExtra ? 'cursor-pointer' : 'cursor-default'}`}
      >
        <span className="text-xs text-gray-300 w-8 shrink-0 text-right font-mono">{seq}</span>
        <span className="text-xs text-gray-400 font-mono w-20 shrink-0">{relTime(ts, startTs)}</span>
        <span className={`text-xs font-mono px-1.5 py-0.5 rounded shrink-0 ${cfg.color}`}>{cfg.label}</span>
        <span className="text-xs text-gray-600 truncate flex-1">{previewText}</span>
        {hasExtra && (open ? <ChevronDown className="w-3 h-3 text-gray-400 shrink-0" /> : <ChevronRight className="w-3 h-3 text-gray-400 shrink-0" />)}
      </button>
      {open && hasExtra && (
        <pre className="mx-3 mb-2 p-2 bg-gray-50 rounded text-xs font-mono text-gray-700 whitespace-pre-wrap overflow-x-auto max-h-64 overflow-y-auto border border-gray-200">
          {JSON.stringify(rest, null, 2)}
        </pre>
      )}
    </div>
  );
}

function MetaRow({ label, value }: { label: string; value?: unknown }) {
  if (value === undefined || value === null || value === '') return null;
  return (
    <div className="flex gap-2 text-sm">
      <span className="text-gray-400 shrink-0 w-28">{label}</span>
      <span className="text-gray-800 font-mono break-all">{String(value)}</span>
    </div>
  );
}

function duration(start?: string, end?: string): string {
  if (!start || !end) return '—';
  const ms = new Date(end).getTime() - new Date(start).getTime();
  if (ms < 1000) return `${ms}ms`;
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`;
  return `${Math.floor(ms / 60000)}m ${Math.floor((ms % 60000) / 1000)}s`;
}

function StatusBadge({ status }: { status: string }) {
  const map: Record<string, string> = {
    completed:   'bg-green-100 text-green-700',
    running:     'bg-blue-100 text-blue-700',
    failed:      'bg-red-100 text-red-700',
    interrupted: 'bg-yellow-100 text-yellow-700',
    pending:     'bg-gray-100 text-gray-500',
  };
  return (
    <span className={`text-xs px-2 py-0.5 rounded font-medium ${map[status] ?? 'bg-gray-100 text-gray-600'}`}>
      {status}
    </span>
  );
}

// Flat message content to a string for display
function flattenContent(content: unknown): string {
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) {
    return content.map(item => {
      if (typeof item === 'string') return item;
      if (typeof item === 'object' && item !== null) {
        const o = item as Record<string, unknown>;
        if (o.type === 'text') return String(o.text ?? '');
        if (o.type === 'thinking') return `<think>${o.thinking}</think>`;
        if (o.type === 'tool_use') return `[Tool: ${o.name}]`;
        if (o.type === 'tool_result') {
          const c = o.content;
          return typeof c === 'string' ? c : JSON.stringify(c);
        }
      }
      return String(item);
    }).join('\n');
  }
  return JSON.stringify(content);
}

type FilterSet = Set<string>;

export default function DebugPanel({ taskId, isRunning, onClose, inline = false }: DebugPanelProps) {
  const [tab, setTab] = useState<Tab>('timeline');
  const [logData, setLogData] = useState<TaskLogData | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [hiddenTypes, setHiddenTypes] = useState<FilterSet>(new Set(['span_start', 'span_end']));

  const fetchLogs = async () => {
    setLoading(true);
    setError(null);
    try {
      const data = await getTaskLogs(taskId);
      setLogData(data);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load logs');
    } finally {
      setLoading(false);
    }
  };

  // Initial fetch + auto-refresh while running
  useEffect(() => {
    fetchLogs();
    if (!isRunning) return;
    const interval = setInterval(fetchLogs, 3000);
    return () => clearInterval(interval);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [taskId, isRunning]);

  const meta = logData?.task_meta;
  const stepLogs = logData?.step_logs ?? [];
  const agentStates = logData?.agent_states ?? {};

  // All unique types present in logs
  const allTypes = Array.from(new Set(stepLogs.map(l => l.type))).sort();
  const visibleLogs = stepLogs.filter(l => !hiddenTypes.has(l.type));

  function toggleType(t: string) {
    setHiddenTypes(prev => {
      const next = new Set(prev);
      next.has(t) ? next.delete(t) : next.add(t);
      return next;
    });
  }

  return (
    <div className={inline ? 'flex h-full flex-col bg-white' : 'fixed inset-0 z-50 flex flex-col bg-white'}>
      {/* Header */}
      <div className="flex items-center gap-3 px-4 py-3 border-b border-gray-200 bg-gray-50 shrink-0">
        <Bug className="w-4 h-4 text-gray-500" />
        <span className="font-semibold text-gray-700 text-sm">Debug Log</span>
        <span className="text-xs font-mono text-gray-400">{taskId}</span>
        {meta && <StatusBadge status={meta.status} />}
        {isRunning && (
          <span className="text-xs text-blue-600 animate-pulse">● live</span>
        )}
        <div className="ml-auto flex items-center gap-2">
          <button
            onClick={fetchLogs}
            disabled={loading}
            className="p-1.5 rounded hover:bg-gray-200 text-gray-500 disabled:opacity-50 transition-colors"
            title="Refresh"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          </button>
          {!inline && (
            <button
              onClick={onClose}
              className="p-1.5 rounded hover:bg-gray-200 text-gray-500 transition-colors"
              title="Close"
            >
              <X className="w-4 h-4" />
            </button>
          )}
        </div>
      </div>

      {/* Task meta strip */}
      {meta && (
        <div className="px-4 py-2 border-b border-gray-100 bg-gray-50 shrink-0 flex flex-wrap gap-x-6 gap-y-1">
          <MetaRow label="status" value={meta.status} />
          <MetaRow label="start" value={meta.start_time ? meta.start_time.slice(0, 19).replace('T', ' ') : undefined} />
          <MetaRow label="duration" value={duration(meta.start_time, meta.end_time)} />
          <MetaRow label="answer" value={meta.final_boxed_answer} />
          {meta.error && <MetaRow label="error" value={meta.error} />}
        </div>
      )}

      {/* Tabs */}
      <div className="flex gap-1 px-4 pt-2 border-b border-gray-200 shrink-0 bg-white">
        {(['timeline', 'messages', 'raw'] as Tab[]).map(t => (
          <button
            key={t}
            onClick={() => setTab(t)}
            className={`px-3 py-1.5 text-sm font-medium rounded-t transition-colors ${
              tab === t
                ? 'bg-white border border-b-white border-gray-200 text-gray-900 -mb-px'
                : 'text-gray-500 hover:text-gray-700'
            }`}
          >
            {t === 'timeline' && `Timeline (${visibleLogs.length})`}
            {t === 'messages' && 'Messages'}
            {t === 'raw' && 'Raw JSON'}
          </button>
        ))}
      </div>

      {/* Body */}
      <div className="flex-1 overflow-hidden flex flex-col">
        {error && (
          <div className="m-4 flex items-center gap-2 text-sm text-red-600 bg-red-50 border border-red-200 rounded px-3 py-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            {error}
          </div>
        )}

        {/* TIMELINE TAB */}
        {tab === 'timeline' && (
          <div className="flex-1 flex flex-col overflow-hidden">
            {/* Type filter chips */}
            <div className="flex flex-wrap gap-1.5 px-4 py-2 border-b border-gray-100 shrink-0">
              {allTypes.map(t => {
                const cfg = typeCfg(t);
                const hidden = hiddenTypes.has(t);
                return (
                  <button
                    key={t}
                    onClick={() => toggleType(t)}
                    className={`text-xs px-2 py-0.5 rounded font-mono transition-opacity ${cfg.color} ${hidden ? 'opacity-30' : 'opacity-100'}`}
                  >
                    {cfg.label} {stepLogs.filter(l => l.type === t).length}
                  </button>
                );
              })}
              {allTypes.length > 0 && (
                <button
                  onClick={() => setHiddenTypes(new Set())}
                  className="text-xs px-2 py-0.5 rounded text-gray-400 hover:text-gray-600"
                >
                  show all
                </button>
              )}
            </div>
            <div className="flex-1 overflow-y-auto font-mono">
              {visibleLogs.length === 0 && !loading && (
                <div className="flex flex-col items-center justify-center h-32 text-gray-400 text-sm gap-2">
                  <Info className="w-5 h-5" />
                  {stepLogs.length === 0
                    ? 'No log entries yet'
                    : 'All entries hidden by filter — click chips above to show'}
                </div>
              )}
              {visibleLogs.map(log => (
                <StepLogRow key={log.seq} log={log} startTs={meta?.start_time} />
              ))}
            </div>
            <div className="px-4 py-1.5 border-t border-gray-100 text-xs text-gray-400 shrink-0 flex items-center gap-1">
              <Clock className="w-3 h-3" />
              {stepLogs.length} total events · {visibleLogs.length} shown
            </div>
          </div>
        )}

        {/* MESSAGES TAB */}
        {tab === 'messages' && (
          <div className="flex-1 overflow-y-auto p-4 space-y-4">
            {Object.entries(agentStates).map(([agentName, stateEntry]) => {
              const history = stateEntry.state?.message_history ?? [];
              return (
                <div key={agentName}>
                  <div className="flex items-center gap-2 mb-2">
                    <Zap className="w-3 h-3 text-gray-400" />
                    <span className="text-xs font-medium text-gray-500">{agentName}</span>
                    <span className="text-xs text-gray-300">({history.length} messages)</span>
                  </div>
                  <div className="space-y-2 ml-4">
                    {history.map((msg, idx) => {
                      const text = flattenContent(msg.content);
                      const isUser = msg.role === 'user';
                      return (
                        <div key={idx} className={`rounded p-2 text-xs ${isUser ? 'bg-gray-100' : 'bg-blue-50'}`}>
                          <div className={`font-semibold mb-1 ${isUser ? 'text-gray-500' : 'text-blue-600'}`}>
                            {String(msg.role)}
                          </div>
                          <pre className="whitespace-pre-wrap text-gray-700 font-mono overflow-x-auto max-h-48 overflow-y-auto">
                            {text.length > 2000 ? text.slice(0, 2000) + '\n…(truncated)' : text}
                          </pre>
                        </div>
                      );
                    })}
                  </div>
                </div>
              );
            })}
            {Object.keys(agentStates).length === 0 && (
              <div className="flex flex-col items-center justify-center h-32 text-gray-400 text-sm gap-2">
                <Info className="w-5 h-5" />
                No agent state captured yet
              </div>
            )}
          </div>
        )}

        {/* RAW JSON TAB */}
        {tab === 'raw' && (
          <div className="flex-1 overflow-auto p-4">
            {logData ? (
              <pre className="text-xs font-mono text-gray-700 whitespace-pre bg-gray-50 p-3 rounded border border-gray-200">
                {JSON.stringify(logData, null, 2)}
              </pre>
            ) : (
              <div className="flex items-center justify-center h-32 text-gray-400 text-sm">
                No data
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}

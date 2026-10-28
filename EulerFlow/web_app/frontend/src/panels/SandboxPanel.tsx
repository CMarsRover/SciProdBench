import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Download, RefreshCw } from 'lucide-react';
import { apiClient } from '../api/client';
import type { PanelContext } from './types';

interface Execution {
  execution_count: number | null;
  sandbox_id: string;
  kind: string;
  source: string;
  stdout: string;
  stderr: string;
  result: string;
  exit_code: number | null;
  ts: string;
}

interface SandboxFile { path: string; size: number; preview: boolean }
interface SandboxView { executions: Execution[]; files: SandboxFile[]; truncated: boolean }

function fileUrl(taskId: string, path: string, preview = false) {
  return `/api/tasks/${encodeURIComponent(taskId)}/sandbox/file?${new URLSearchParams({ path, preview: String(preview) })}`;
}

export default function SandboxPanel({ taskId, isRunning }: PanelContext) {
  const selectedTask = useRef(taskId); selectedTask.current = taskId;
  const requestNumber = useRef(0);
  const [preview, setPreview] = useState<{ path: string; text?: string; image?: string } | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const query = useQuery({
    queryKey: ['sandbox', taskId],
    queryFn: async () => (await apiClient.get<SandboxView>(`/api/tasks/${encodeURIComponent(taskId!)}/sandbox`)).data,
    enabled: !!taskId,
    refetchInterval: isRunning ? 1500 : false,
  });

  useEffect(() => { setPreview(null); setError(''); }, [taskId]);
  useEffect(() => () => { if (preview?.image) URL.revokeObjectURL(preview.image); }, [preview]);

  const showFile = async (file: SandboxFile) => {
    if (!taskId) return;
    const selected = taskId, request = ++requestNumber.current;
    setBusy(true);
    setError('');
    try {
      const response = await fetch(fileUrl(taskId, file.path, true));
      if (!response.ok) throw new Error('文件暂不可预览，可以下载查看。');
      const type = response.headers.get('content-type') || '';
      if (type.startsWith('image/png')) {
        const blob = await response.blob();
        if (selectedTask.current !== selected || request !== requestNumber.current) return;
        setPreview({ path: file.path, image: URL.createObjectURL(blob) });
      } else if (type.startsWith('text/plain')) {
        const text = await response.text();
        if (selectedTask.current !== selected || request !== requestNumber.current) return;
        setPreview({ path: file.path, text });
      } else throw new Error('该类型仅支持下载。');
    } catch (value) {
      if (selectedTask.current !== selected || request !== requestNumber.current) return;
      setError(value instanceof Error ? value.message : '无法预览文件。');
    } finally { if (request === requestNumber.current) setBusy(false); }
  };

  if (!taskId) return <p className="p-4 text-sm text-[#8a8176]">选择一次研究，查看沙箱执行和产物。</p>;
  return <section className="h-full space-y-4 overflow-auto p-3 text-sm" aria-label="计算沙箱">
    <div className="flex items-center justify-between gap-2">
      <p className="text-xs text-[#8a8176]">代码、输出与任务文件 · 只读</p>
      <button aria-label="刷新沙箱" onClick={() => void query.refetch()} className="rounded border p-1.5"><RefreshCw className="h-4 w-4" /></button>
    </div>
    {query.isError && <p role="alert">暂时无法读取沙箱记录，请稍后刷新。</p>}
    {query.isLoading && <p>正在读取沙箱记录…</p>}
    {!query.isLoading && !query.isError && !query.data?.executions.length && <p className="text-[#8a8176]">本次研究尚无沙箱执行记录。</p>}
    {query.data?.executions.map((execution, index) => <details key={`${execution.execution_count}-${index}`} className="rounded border border-[#ded4c6] bg-white/60 p-2" open={index === query.data!.executions.length - 1}>
      <summary className="cursor-pointer">#{execution.execution_count ?? index + 1} {execution.kind === 'python' ? 'Python' : '命令'} · 退出码 {execution.exit_code ?? '未记录'}</summary>
      {execution.ts && <p className="mt-2 break-all text-xs text-[#8a8176]">{execution.ts}</p>}
      <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-words rounded bg-[#f4efe6] p-2">{execution.source || '未记录代码'}</pre>
      {execution.stdout && <div className="mt-2"><p className="text-xs">标准输出</p><pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words">{execution.stdout}</pre></div>}
      {execution.stderr && <div className="mt-2 text-[#9d4d2d]"><p className="text-xs">标准错误</p><pre className="max-h-64 overflow-auto whitespace-pre-wrap break-words">{execution.stderr}</pre></div>}
      {execution.result && <pre className="mt-2 max-h-64 overflow-auto whitespace-pre-wrap break-words">{execution.result}</pre>}
    </details>)}
    <div className="border-t border-[#ded4c6] pt-3"><h3 className="font-medium">任务文件</h3>
      {!query.data?.files.length && <p className="mt-2 text-[#8a8176]">暂无可用产物，文件回收后可刷新查看。</p>}
      {query.data?.files.map(file => <div key={file.path} className="mt-2 flex items-center gap-2 rounded border border-[#ded4c6] p-2">
        <span className="min-w-0 flex-1 break-all text-xs">{file.path}<span className="block text-[#8a8176]">{file.size.toLocaleString()} 字节</span></span>
        {file.preview && <button disabled={busy} onClick={() => void showFile(file)} className="text-xs text-[#405b68]">预览</button>}
        <a href={fileUrl(taskId, file.path)} download aria-label={`下载 ${file.path}`}><Download className="h-4 w-4" /></a>
      </div>)}
    </div>
    {query.data?.truncated && <p className="text-xs text-[#8a8176]">展示最近的执行与部分文件；长输出按大小截断。</p>}
    {error && <p role="alert" className="text-xs text-[#9d4d2d]">{error}</p>}
    {preview && <div className="rounded border border-[#ded4c6] p-2"><div className="flex justify-between gap-2"><strong className="break-all text-xs">{preview.path}</strong><button aria-label="关闭文件预览" onClick={() => setPreview(null)}>×</button></div>{preview.image ? <img src={preview.image} alt={preview.path} className="mt-2 max-w-full" /> : <pre className="mt-2 max-h-96 overflow-auto whitespace-pre-wrap break-words text-xs">{preview.text}</pre>}</div>}
  </section>;
}

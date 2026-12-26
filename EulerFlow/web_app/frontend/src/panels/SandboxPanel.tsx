import { useQuery } from '@tanstack/react-query';
import { Download, RefreshCw } from 'lucide-react';
import { useState } from 'react';
import { apiClient } from '../api/client';
import type { PanelContext } from './types';

type Output = { name: string; size: number; crc: number };
type Snapshot = { state: 'live' | 'saved' | 'recovered' | 'unavailable'; partial: boolean; files: Output[]; runs: string[] };
const labels = { live: '实时产物', saved: '历史快照', recovered: '日志恢复', unavailable: '暂无快照' };

export default function SandboxPanel({ taskId, status, isRunning, trajectory }: PanelContext) {
  const [attempt, setAttempt] = useState('');
  const [selected, select] = useState('');
  const path = `/api/tasks/${taskId}/artifacts`;
  const query = useQuery({
    queryKey: ['artifacts', taskId, status, trajectory?.run_id, attempt],
    queryFn: async () => (await apiClient.get<Snapshot>(path, {params: {attempt: attempt || undefined}})).data,
    enabled: !!taskId, retry: false, refetchInterval: isRunning ? 15000 : false,
  });
  const files = query.data?.files ?? [];
  const file = files.find(f => f.name === selected) ?? files[0];
  const url = (item: Output) => apiClient.getUri({ url: path, params: { name: item.name, crc: item.crc, attempt: attempt || undefined } });
  const image = /\.(png|jpe?g|webp|gif)$/i.test(file?.name ?? '');
  const readable = /\.(txt|md|py|csv|tsv|jsonl?|log|ya?ml|r|sh|toml)$/i.test(file?.name ?? '');
  const preview = useQuery({
    queryKey: ['preview', taskId, attempt, file?.name, file?.crc],
    enabled: !!file && readable, retry: false,
    queryFn: async () => (await apiClient.get<string>(path, {
      params: { name: file.name, preview: true, attempt: attempt || undefined }, responseType: 'text',
    })).data,
  });
  if (!taskId) return <p className="p-4 text-xs">尚未选择任务</p>;
  return <div className="flex h-full flex-col text-xs">
    <div className="flex items-center gap-3 border-b border-[#ded4c6] px-3 py-2">
      {(attempt || !!query.data?.runs?.length) && <select aria-label="产物版本" value={attempt}
        className="min-w-0" onChange={e => { setAttempt(e.target.value); select(''); }}>
        <option value="">当前运行</option>
        {query.data?.runs.map((run, i) => <option key={run} value={i}>第 {i + 1} 次 · {run}</option>)}
      </select>}
      <strong>{query.isError ? '产物不可用' : query.data ? labels[query.data.state] + ' · ' + files.length : '任务产物'}</strong>
      {query.data?.partial && <span>部分文件未归档（上限 500 个，共 64 MiB）</span>}
      {query.isError && <span role="alert">读取失败，请检查沙箱服务</span>}
      <button className="ml-auto" title="刷新产物" onClick={() => query.refetch()}>
        <RefreshCw size={15} className={query.isFetching ? 'animate-spin' : ''} />
      </button>
    </div>
    {!file && !query.isError && <p className="m-auto p-3">{query.isPending ? '读取中…' :
      query.data?.state === 'unavailable' ? '暂无沙箱快照' : isRunning ? '等待生成文件…' : '未生成文件'}</p>}
    {file && <div className="flex min-h-0 flex-1">
      <div className="w-2/5 max-w-sm overflow-auto border-r border-[#ded4c6]">
        {files.map(f => <div key={f.name} className={f === file ? 'flex bg-[#e2ecdf]' : 'flex hover:bg-white'}>
          <button className="min-w-0 flex-1 truncate px-3 py-2 text-left" title={f.name} onClick={() => select(f.name)}>{f.name}</button>
          <a className="p-2" href={url(f)} download title={`下载 ${f.name}`}><Download size={14} /></a>
        </div>)}
      </div>
      <div className="flex-1 overflow-auto p-3">
        <div className="mb-2 break-all font-medium">{file.name} · {file.size.toLocaleString()} B</div>
        {image ? <img className="max-w-full" src={url(file) + '&preview=true'} alt={file.name} /> :
          readable ? <pre className="whitespace-pre-wrap break-all">{preview.isError ? '预览失败' : preview.data ?? '读取中…'}
            {file.size > 65536 && '\n…仅显示前 64 KiB'}</pre> : <a href={url(file)} download className="underline">下载文件</a>}
      </div>
    </div>}
  </div>;
}

import { useEffect, useRef, useState } from 'react';
import { Camera, Download, SkipForward, Square, Video, X } from 'lucide-react';
import AssignmentMap from './AssignmentMap';
import SandboxPanel from './SandboxPanel';
import ContextPanel from './ContextPanel';
import WorkerDetailPanel from './WorkerDetailPanel';
import PlanPanel from '../components/task/PlanPanel';
import TrajectoryView from '../components/trajectory/TrajectoryView';
import MarkdownRenderer from '../components/common/MarkdownRenderer';
import { startCapture } from './demoCapture';
import { scenes, type Scene } from './demoScenes';
import type { PanelContext } from './types';

type FileLink = { name: string; url: string };
type Props = { ctx: PanelContext; offline: boolean; onClose: () => void };

function View({ ctx, scene }: { ctx: PanelContext; scene: Scene }) {
  const t = ctx.trajectory;
  if (!t) return <p>加载研究记录…</p>;
  switch (scene.id) {
    case 'map': return <AssignmentMap {...ctx} />;
    case 'plan': return <PlanPanel items={t.plan} />;
    case 'worker': return <WorkerDetailPanel {...ctx} selection={scene.selection ?? null} />;
    case 'sandbox': return <SandboxPanel {...ctx} />;
    case 'context': return <ContextPanel {...ctx} />;
    case 'end': return <div className="mx-auto max-w-4xl p-6">
      <MarkdownRenderer content={t.status === 'completed' ? t.final_answer || t.summary || '暂无报告' : t.error || scene.label} />
    </div>;
    case 'trace': return <div className="mx-auto max-w-4xl p-6">
      {t.turns.length ? <TrajectoryView trajectory={t} thinkingExpanded={false} onOpenWorker={ctx.setSelection} /> : '等待首轮响应…'}
    </div>;
  }
}

export default function DemoRecorder({ ctx, offline, onClose }: Props) {
  const [mode, setMode] = useState<'ready' | 'starting' | 'recording' | 'done'>('ready');
  const [error, setError] = useState('');
  const [saved, setSaved] = useState('');
  const history = useRef<HTMLDivElement>(null);
  const backup = useRef<ReturnType<typeof window.eulerRecordings.create> | null>(null);
  const [files, setFiles] = useState<FileLink[]>([]);
  const [step, setStep] = useState(0);
  const [sequence, setSequence] = useState<Scene[]>(() => ctx.trajectory ? scenes(ctx.trajectory) : []);
  const scene = sequence[step];
  const viewport = useRef<HTMLDivElement>(null);
  const capture = useRef<Awaited<ReturnType<typeof startCapture>> | null>(null);
  const urls = useRef<string[]>([]);
  const alive = useRef(true);
  const recording = mode === 'recording';
  const latest = useRef(ctx.trajectory);
  if (ctx.trajectory) latest.current = ctx.trajectory;

  useEffect(() => {
    alive.current = true;
    return () => {
      alive.current = false;
      capture.current?.stop();
      urls.current.forEach(url => URL.revokeObjectURL(url));
    };
  }, []);

  useEffect(() => {
    if (mode === 'ready') return;
    const warn = (event: BeforeUnloadEvent) => { event.preventDefault(); event.returnValue = true; };
    window.addEventListener('beforeunload', warn);
    return () => window.removeEventListener('beforeunload', warn);
  }, [mode]);

  function save(blob: Blob, suffix: string) {
    if (!alive.current) return;
    const url = URL.createObjectURL(blob);
    urls.current.push(url);
    const name = 'EulerFlow-' + ctx.taskId + '-' + String(urls.current.length).padStart(3, '0') + '-' + suffix;
    if (suffix.endsWith('.jpg')) backup.current?.write('photo', blob, name);
    setFiles(prev => [{ url, name }, ...prev]);
  }

  async function begin() {
    setMode('starting');
    setError('');
    try {
      const store = window.eulerRecordings.create(setSaved);
      backup.current = store;
      const session = await startCapture(blob => {
        if (!alive.current) return;
        if (blob.size) save(blob, '演示.webm');
        else setError('未收到视频数据');
        capture.current = null;
        setMode('done');
      }, setError, chunk => store.write('video', chunk));
      if (!alive.current) { session.stop(); return; }
      capture.current = session;
      if (latest.current) setSequence(scenes(latest.current));
      setMode('recording');
    } catch (e) {
      setError(e instanceof Error ? e.message : '无法录制');
      setMode('ready');
    }
  }

  function shot() {
    const label = scene.label.replace(/[^\w\u4e00-\u9fff-]/g, '_');
    capture.current?.screenshot(blob => save(blob, label + '.jpg'));
  }

  function advance() {
    const t = latest.current;
    if (!t || scene.id === 'end') { capture.current?.stop(); return; }
    const next = scenes(t);
    // Finish the current pass for historical tasks. Live runs move to their
    // terminal report at the next transition once a terminal event arrives.
    if (next[next.length - 1]?.id === 'end' && sequence[sequence.length - 1]?.id !== 'end') {
      setSequence(next);
      setStep(next.length - 1);
    } else if (scene.id === 'map') {
      setSequence(next);
      setStep(2);
    } else if (step + 1 < sequence.length) setStep(step + 1);
    else { setSequence(next); setStep(0); }
  }

  useEffect(() => {
    if (!recording || !scene) return;
    const snap = window.setTimeout(shot, 7500);
    const next = window.setTimeout(advance, 15000);
    const start = performance.now();
    const scroll = window.setInterval(() => {
      const root = viewport.current;
      if (!root || scene.id === 'map') return;
      const area = Array.from(root.querySelectorAll<HTMLElement>('.overflow-y-auto,.overflow-auto'))
        .find(el => el.scrollHeight > el.clientHeight) ?? root;
      const fraction = Math.min(1, Math.max(0, (performance.now() - start - 1500) / 11500));
      const distance = area.scrollHeight - area.clientHeight;
      area.scrollTop = scene.id === 'trace' || scene.id === 'worker'
        ? Math.max(0, distance - (1 - fraction) * area.clientHeight * 1.8)
        : distance * fraction;
    }, 60);
    return () => { clearTimeout(snap); clearTimeout(next); clearInterval(scroll); };
  }, [recording, step, sequence]);

  return <div role="dialog" aria-modal="true" aria-label="自动演示"
    className="fixed inset-0 z-50 flex flex-col bg-[#fcfbf8] text-sm">
    <header className="flex flex-wrap items-center gap-4 border-b bg-white px-5 py-3">
      <strong className="text-[#23594a]">EulerFlow</strong>
      <span>{mode === 'done' ? '录制素材' : scene?.label}</span>
      {recording && <span className="text-xs text-stone-500">{step + 1} / {sequence.length}</span>}
      <div className="ml-auto flex items-center gap-4">
        {saved && <span className="text-xs">{saved}</span>}
        {mode === 'ready' && <button onClick={() => {
          if (history.current) {
            history.current.hidden = !history.current.hidden;
            if (!history.current.hidden) window.eulerRecordings.list(history.current);
          }
        }}>录制备份</button>}
        {mode === 'ready' && <button onClick={begin} className="flex items-center gap-2 rounded bg-[#23594a] px-4 py-2 text-white"><Video size={16}/>开始录制</button>}
        {mode === 'starting' && '等待共享当前标签页…'}
        {recording && <>
          <button title="截图" onClick={shot}><Camera size={18}/></button>
          <button title="下一幕" onClick={advance}><SkipForward size={18}/></button>
          <button title="停止录制" onClick={() => capture.current?.stop()} className="flex items-center gap-1 text-red-700"><Square size={15}/>停止录制</button>
        </>}
        {mode !== 'starting' && !recording && <button title="关闭演示" onClick={() => {
          if (!files.length || confirm('关闭前请确认已下载所需素材。浏览器备份可能被清理。')) onClose();
        }}><X size={18}/></button>}
      </div>
    </header>
    {mode === 'ready' && <div hidden ref={history} className="max-h-[50vh] overflow-auto border-b p-4 leading-8 text-[#23594a] [&_button]:mx-2 [&_button]:underline"/>}
    {(error || offline) && <p role="alert" className="bg-red-50 p-2 text-red-800">{error || '后端连接中断，画面可能未更新'}</p>}
    {mode === 'done' ? <div className="overflow-auto p-6">
      {files.filter(f => f.name.endsWith('.webm')).map(f =>
        <a className="mb-5 flex items-center gap-2 text-[#23594a] underline" key={f.url} href={f.url} download={f.name}><Download size={16}/>下载演示视频</a>)}
      <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
        {files.filter(f => f.name.endsWith('.jpg')).reverse().map(f =>
          <a key={f.url} href={f.url} download={f.name} className="break-all text-xs">
            <img loading="lazy" className="mb-2 w-full border" src={f.url} alt="" />{f.name}
          </a>)}
      </div>
    </div> : <div key={step} ref={viewport} className="min-h-0 flex-1 overflow-auto">
      {scene && <View ctx={ctx} scene={scene}/>}
    </div>}
  </div>;
}

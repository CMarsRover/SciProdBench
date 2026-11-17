import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { Bot, File, Loader2, Square } from 'lucide-react';
import {
  cancelTask,
  createTask,
  deleteTask,
  getTask,
  listConfigs,
  listTasks,
  pauseTask,
  resumeTask,
  uploadFile,
} from './api/tasks';
import { generateShareHTML } from './utils/shareExport';
import { useTrajectory } from './hooks/useTrajectory';
import { usePanelLayout } from './hooks/usePanelLayout';
import { useMediaQuery } from './hooks/useMediaQuery';
import { DEFAULT_OPEN, PANELS } from './panels/registry';
import type { PanelContext } from './panels/types';
import type { FileInfo, TaskStatus, UploadResponse } from './types/task';
import type { WorkerSelection } from './types/trajectory';
import AppShell from './components/layout/AppShell';
import Header from './components/layout/Header';
import Sidebar from './components/layout/Sidebar';
import TaskComposer from './components/task/TaskComposer';
import CompletedView from './components/task/CompletedView';
import TrajectoryView from './components/trajectory/TrajectoryView';
import MarkdownRenderer from './components/common/MarkdownRenderer';

const ACTIVE_STATUSES: TaskStatus[] = ['running', 'pending'];

export default function App() {
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [inputValue, setInputValue] = useState('');
  const [configPath, setConfigPath] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [uploadedFile, setUploadedFile] = useState<UploadResponse | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isSharing, setIsSharing] = useState(false);
  const [selection, setSelection] = useState<WorkerSelection | null>(null);
  const [userScrolledUp, setUserScrolledUp] = useState(false);

  const fileInputRef = useRef<HTMLInputElement>(null);
  const scrollRef = useRef<HTMLDivElement>(null);

  const layout = usePanelLayout(DEFAULT_OPEN);
  const narrow = useMediaQuery('(max-width: 1100px)');

  // --- queries ---
  const { data: configData } = useQuery({ queryKey: ['configs'], queryFn: listConfigs });
  useEffect(() => {
    if (configData?.default && !configPath) setConfigPath(configData.default);
  }, [configData, configPath]);

  const { data: taskList, refetch: refetchTasks } = useQuery({
    queryKey: ['tasks'],
    queryFn: () => listTasks(1, 50),
    refetchInterval: 5000,
  });

  const { data: selectedTask, refetch: refetchSelectedTask } = useQuery({
    queryKey: ['task', selectedTaskId],
    queryFn: () => (selectedTaskId ? getTask(selectedTaskId) : null),
    enabled: !!selectedTaskId,
    refetchInterval: (query) => {
      const s = query.state.data?.status;
      return s === 'running' || s === 'pending' ? 1500 : false;
    },
  });

  const status = selectedTask?.status;
  const isActive = !!status && ACTIVE_STATUSES.includes(status);
  const runningTask = taskList?.tasks.find((t) => t.status === 'running' || t.status === 'pending');
  const isAnyTaskRunning = !!runningTask;

  const { trajectory } = useTrajectory(selectedTaskId, status);

  // Refresh sidebar + selected task when a run reaches a terminal state.
  useEffect(() => {
    if (status && !isActive) {
      refetchTasks();
    }
  }, [status, isActive, refetchTasks]);

  // --- mutations ---
  const createMutation = useMutation({
    mutationFn: createTask,
    onSuccess: (task) => {
      setSelectedTaskId(task.id);
      setInputValue('');
      setUploadedFile(null);
      setUserScrolledUp(false);
      if (fileInputRef.current) fileInputRef.current.value = '';
      refetchTasks();
    },
  });
  const deleteMutation = useMutation({
    mutationFn: deleteTask,
    onSuccess: (_, id) => {
      if (selectedTaskId === id) setSelectedTaskId(null);
      refetchTasks();
    },
  });
  const cancelMutation = useMutation({ mutationFn: cancelTask, onSuccess: () => { refetchTasks(); refetchSelectedTask(); } });
  const pauseMutation = useMutation({ mutationFn: pauseTask, onSuccess: () => { refetchTasks(); refetchSelectedTask(); } });
  const resumeMutation = useMutation({ mutationFn: resumeTask, onSuccess: () => { refetchTasks(); refetchSelectedTask(); } });

  // --- handlers ---
  const handleSubmit = () => {
    if (!inputValue.trim() || createMutation.isPending || isAnyTaskRunning || isUploading) return;
    createMutation.mutate({
      task_description: inputValue,
      config_path: configPath || configData?.default || 'config/agent_review_harness.yaml',
      file_id: uploadedFile?.file_id,
    });
  };

  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setIsUploading(true);
    try {
      setUploadedFile(await uploadFile(file));
    } catch (err) {
      console.error('Upload failed:', err);
    } finally {
      setIsUploading(false);
    }
  };

  const handleRemoveFile = () => {
    setUploadedFile(null);
    if (fileInputRef.current) fileInputRef.current.value = '';
  };

  const handleShare = async () => {
    if (!selectedTask || !trajectory) return;
    setIsSharing(true);
    try {
      const html = generateShareHTML({ task: selectedTask, trajectory });
      const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      const slug = selectedTask.task_description.slice(0, 40).replace(/[^\w一-鿿]/g, '_');
      a.href = url;
      a.download = `eulerflow_${slug}_${new Date().toISOString().slice(0, 10)}.html`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } finally {
      setIsSharing(false);
    }
  };

  const handleOpenWorker = useCallback(
    (sel: WorkerSelection) => {
      setSelection(sel);
      layout.openPanel('worker');
    },
    [layout],
  );

  // --- auto-scroll while running ---
  const handleScroll = useCallback(() => {
    const el = scrollRef.current;
    if (!el) return;
    const nearBottom = el.scrollHeight - el.scrollTop - el.clientHeight < 120;
    setUserScrolledUp(!nearBottom);
  }, []);

  useEffect(() => {
    if (isActive && !userScrolledUp && scrollRef.current) {
      scrollRef.current.scrollTop = scrollRef.current.scrollHeight;
    }
  }, [trajectory, isActive, userScrolledUp]);

  useEffect(() => {
    setUserScrolledUp(false);
    setSelection(null);
  }, [selectedTaskId]);

  // --- panel context (single object shared by Header + AppShell) ---
  const panelCtx: PanelContext = useMemo(
    () => ({
      taskId: selectedTaskId,
      trajectory,
      status,
      isRunning: isActive,
      selection,
      setSelection,
      openPanel: layout.openPanel,
    }),
    [selectedTaskId, trajectory, status, isActive, selection, layout.openPanel],
  );

  return (
    <div className="flex h-screen overflow-hidden bg-[var(--euler-paper)] text-[var(--euler-ink)]">
      {/* Left sidebar */}
      <div
        style={{ width: sidebarOpen ? 256 : 0 }}
        className="flex-shrink-0 overflow-hidden border-r border-[#ded4c6] bg-[#fbf7ef]/95 shadow-[0_10px_30px_rgba(39,35,31,0.08)] backdrop-blur transition-[width] duration-200"
      >
        <Sidebar
          tasks={taskList?.tasks ?? []}
          selectedTaskId={selectedTaskId}
          isAnyTaskRunning={isAnyTaskRunning}
          onSelect={setSelectedTaskId}
          onNew={() => { setSelectedTaskId(null); setInputValue(''); }}
          onDelete={(id) => { if (confirm('删除这次研究会话？')) deleteMutation.mutate(id); }}
        />
      </div>

      {/* Main column */}
      <div className="flex min-w-0 flex-1 flex-col">
        <Header
          sidebarOpen={sidebarOpen}
          onToggleSidebar={() => setSidebarOpen((o) => !o)}
          hasTask={!!selectedTaskId}
          status={status}
          currentTurn={trajectory?.current_turn ?? selectedTask?.current_turn ?? 0}
          stepCount={trajectory?.step_count ?? selectedTask?.step_count ?? 0}
          onPause={() => runningTask && pauseMutation.mutate(runningTask.id)}
          onStop={() => runningTask && cancelMutation.mutate(runningTask.id)}
          onResume={() => selectedTask?.status === 'paused' && resumeMutation.mutate(selectedTask.id)}
          pausePending={pauseMutation.isPending}
          stopPending={cancelMutation.isPending}
          resumePending={resumeMutation.isPending}
          panels={PANELS}
          layout={layout}
          panelCtx={panelCtx}
          onShare={handleShare}
          sharing={isSharing}
        />

        <AppShell ctx={panelCtx} layout={layout} narrow={narrow}>
          <div ref={scrollRef} onScroll={handleScroll} className="h-full overflow-y-auto overscroll-contain bg-transparent">
            {!selectedTask ? (
              <WelcomeScreen isAnyTaskRunning={isAnyTaskRunning} />
            ) : (
              <div className="mx-auto max-w-3xl space-y-6 p-4">
                <UserBubble content={selectedTask.task_description} fileInfo={selectedTask.file_info} />
                <ConversationBody
                  status={status}
                  trajectory={trajectory}
                  errorMessage={selectedTask.error_message}
                  onOpenWorker={handleOpenWorker}
                />
              </div>
            )}
          </div>
        </AppShell>

        <TaskComposer
          configs={configData?.configs ?? []}
          configPath={configPath}
          onConfigChange={setConfigPath}
          inputValue={inputValue}
          onInputChange={setInputValue}
          onSubmit={handleSubmit}
          disabled={isAnyTaskRunning}
          uploadedFile={uploadedFile}
          onFileSelect={handleFileSelect}
          onRemoveFile={handleRemoveFile}
          isUploading={isUploading}
          createPending={createMutation.isPending}
          fileInputRef={fileInputRef}
        />
      </div>
    </div>
  );
}

function ConversationBody({
  status,
  trajectory,
  errorMessage,
  onOpenWorker,
}: {
  status?: TaskStatus;
  trajectory: ReturnType<typeof useTrajectory>['trajectory'];
  errorMessage: string | null;
  onOpenWorker: (sel: WorkerSelection) => void;
}) {
  const isActive = status === 'running' || status === 'pending';

  if (!trajectory) {
    return (
      <div className="flex items-center gap-2 text-[#7d746a]">
        <Loader2 className="h-4 w-4 animate-spin" />
        <span>加载研究轨迹...</span>
      </div>
    );
  }

  return (
    <>
      {isActive && (
        <>
          <TrajectoryView trajectory={trajectory} thinkingExpanded onOpenWorker={onOpenWorker} />
          <div className="flex items-center gap-2 text-[#7d746a]">
            <Loader2 className="h-4 w-4 animate-spin" />
            <span>正在推演...</span>
          </div>
        </>
      )}

      {status === 'completed' && <CompletedView trajectory={trajectory} onOpenWorker={onOpenWorker} />}

      {status === 'paused' && (
        <>
          <CompletedView trajectory={trajectory} onOpenWorker={onOpenWorker} />
          <div className="flex items-start gap-4">
            <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-[var(--euler-copper)]">
              <svg className="h-4 w-4 fill-white" viewBox="0 0 24 24"><rect x="6" y="4" width="4" height="16" /><rect x="14" y="4" width="4" height="16" /></svg>
            </div>
            <div className="flex-1 rounded-lg border border-[#d9c7a7] bg-[#fff8eb] p-4">
              <p className="font-medium text-[var(--euler-copper)]">研究已暂停</p>
              <p className="mt-1 text-sm text-[#8a6744]">进度已保存，可继续恢复这条研究线索。</p>
            </div>
          </div>
        </>
      )}

      {status === 'failed' && errorMessage && (
        <div className="flex items-start gap-4">
          <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-[var(--euler-copper)]">
            <Bot className="h-5 w-5 text-white" />
          </div>
          <div className="flex-1 rounded-lg border border-[#e3b9a4] bg-[#fff4ee] p-4">
            <p className="mb-2 font-medium text-[var(--euler-copper)]">错误</p>
            <pre className="whitespace-pre-wrap text-sm text-[#9d4d2d]">{errorMessage}</pre>
          </div>
        </div>
      )}

      {status === 'cancelled' && (
        <div className="flex items-start gap-4">
          <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-[#8a8176]">
            <Square className="h-4 w-4 text-white" />
          </div>
          <div className="flex-1 rounded-lg border border-[#ded4c6] bg-white/60 p-4">
            <p className="text-[#7d746a]">研究任务已停止。</p>
          </div>
        </div>
      )}
    </>
  );
}

function UserBubble({ content, fileInfo }: { content: string; fileInfo: FileInfo | null }) {
  return (
    <div className="flex items-start gap-4">
      <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-[var(--euler-graphite)]">
        <span className="text-sm font-medium text-white">U</span>
      </div>
      <div className="flex-1 space-y-3">
        {fileInfo && (
          <div className="inline-flex items-center gap-2 rounded-lg border border-[#d8d0c4] bg-white/55 px-3 py-1.5">
            <File className="h-4 w-4 text-[var(--euler-sage)]" />
            <span className="text-sm text-[var(--euler-graphite)]">{fileInfo.file_name}</span>
            <span className="text-xs text-[#8a8176]">({fileInfo.file_type})</span>
          </div>
        )}
        <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
          <MarkdownRenderer content={content} />
        </div>
      </div>
    </div>
  );
}

function WelcomeScreen({ isAnyTaskRunning }: { isAnyTaskRunning: boolean }) {
  return (
    <div className="flex h-full flex-col items-center justify-center px-8 py-10">
      <div className="mb-7 flex flex-col items-center gap-5">
        <div className="flex items-center justify-center gap-4">
          <img src="/north_star_researcher_logo.svg" alt="欧拉" className="h-16 w-16 rounded-2xl shadow-[0_24px_70px_rgba(39,35,31,0.12)]" />
          <div className="text-left">
            <p className="text-xs uppercase tracking-[0.38em] text-[var(--euler-sage)]">EulerFlow</p>
            <h1 className="font-serif text-5xl leading-none text-[var(--euler-ink)]">欧拉</h1>
          </div>
        </div>
        <p className="text-[11px] leading-relaxed tracking-[0.18em] text-[#9a948c] sm:text-sm sm:tracking-[0.36em]">探索 · 发现 · 照亮</p>
      </div>
      <div className="mt-2 grid w-full max-w-3xl grid-cols-1 gap-3 sm:grid-cols-3">
        {['文献调研', '逻辑推演', '模拟计算'].map((label) => (
          <div key={label} className="rounded-lg border border-[#ded4c6] bg-white/55 px-4 py-3 text-center text-sm text-[#6f665d] shadow-[0_10px_30px_rgba(39,35,31,0.08)]">
            {label}
          </div>
        ))}
      </div>
      {isAnyTaskRunning && (
        <div className="mt-6 rounded-lg border border-[#d9c7a7] bg-[#fff8eb] px-4 py-2 text-sm text-[var(--euler-copper)]">
          当前已有研究任务运行中，请等待它结束。
        </div>
      )}
    </div>
  );
}

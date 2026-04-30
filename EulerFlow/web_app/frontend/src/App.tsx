import { useState, useRef, useEffect, useCallback } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { Bot, Send, Plus, Trash2, Loader2, Menu, X, Square, Paperclip, File, ChevronDown, ChevronRight, Brain, Search, Globe, Code, Lightbulb, Wrench, List, CheckCircle, ClipboardList, Bug, Share2 } from 'lucide-react';
import { createTask, listTasks, getTask, getTaskStatus, deleteTask, cancelTask, pauseTask, resumeTask, listConfigs, uploadFile, getTaskPlan, getTaskLogs } from './api/tasks';
import { generateShareHTML } from './utils/shareExport';
import { usePolling } from './hooks/usePolling';
import type { Message, StepLog, TaskStatusUpdate, UploadResponse, FileInfo, PlanItem, PlanResponse, AgentStateEntry } from './types/task';
import MarkdownRenderer from './components/common/MarkdownRenderer';
import PlanPanel from './components/task/PlanPanel';
import DebugPanel from './components/task/DebugPanel';

export default function App() {
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null);
  const [inputValue, setInputValue] = useState('');
  const [configPath, setConfigPath] = useState('');
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [userScrolledUp, setUserScrolledUp] = useState(false);
  const [uploadedFile, setUploadedFile] = useState<UploadResponse | null>(null);
  const [isUploading, setIsUploading] = useState(false);
  const [accumulatedMessages, setAccumulatedMessages] = useState<Message[]>([]);
  // Per-task message cache so switching conversations preserves accumulated history
  const messagesCacheRef = useRef<Map<string, Message[]>>(new Map());
  const [debugOpen, setDebugOpen] = useState(false);
  const [isSharing, setIsSharing] = useState(false);
  const messagesEndRef = useRef<HTMLDivElement>(null);
  const messagesContainerRef = useRef<HTMLDivElement>(null);
  const fileInputRef = useRef<HTMLInputElement>(null);

  // Sidebar widths & panel state
  const [leftWidth, setLeftWidth] = useState(256);
  const [rightWidth, setRightWidth] = useState(288);
  const [planPanelOpen, setPlanPanelOpen] = useState(true);

  // Resize refs — track drag state without re-renders
  const leftResizing = useRef(false);
  const leftStartX = useRef(0);
  const leftStartW = useRef(0);
  const rightResizing = useRef(false);
  const rightStartX = useRef(0);
  const rightStartW = useRef(0);

  useEffect(() => {
    const onMove = (e: MouseEvent) => {
      if (leftResizing.current) {
        const delta = e.clientX - leftStartX.current;
        setLeftWidth(Math.min(480, Math.max(160, leftStartW.current + delta)));
      }
      if (rightResizing.current) {
        const delta = e.clientX - rightStartX.current;
        // dragging left → panel grows (subtract delta)
        setRightWidth(Math.min(600, Math.max(200, rightStartW.current - delta)));
      }
    };
    const onUp = () => {
      leftResizing.current = false;
      rightResizing.current = false;
      document.body.style.cursor = '';
      document.body.style.userSelect = '';
    };
    document.addEventListener('mousemove', onMove);
    document.addEventListener('mouseup', onUp);
    return () => {
      document.removeEventListener('mousemove', onMove);
      document.removeEventListener('mouseup', onUp);
    };
  }, []);

  // Fetch configs
  const { data: configData } = useQuery({
    queryKey: ['configs'],
    queryFn: listConfigs,
  });

  // Sync default config once loaded
  useEffect(() => {
    if (configData?.default && !configPath) {
      setConfigPath(configData.default);
    }
  }, [configData, configPath]);

  // Fetch task list
  const { data: taskList, refetch: refetchTasks } = useQuery({
    queryKey: ['tasks'],
    queryFn: () => listTasks(1, 50),
    refetchInterval: 5000,
  });

  // Fetch selected task
  const { data: selectedTask, refetch: refetchSelectedTask } = useQuery({
    queryKey: ['task', selectedTaskId],
    queryFn: () => (selectedTaskId ? getTask(selectedTaskId) : null),
    enabled: !!selectedTaskId,
  });

  // Check if any task is currently running (paused tasks don't block new chats)
  const runningTask = taskList?.tasks.find(t => t.status === 'running' || t.status === 'pending');
  const isAnyTaskRunning = !!runningTask;

  // Poll for status updates only when selected task is active
  const isSelectedTaskActive = selectedTask?.status === 'pending' || selectedTask?.status === 'running';
  const isSelectedTaskCompleted = selectedTask?.status === 'completed' || selectedTask?.status === 'failed' || selectedTask?.status === 'cancelled' || selectedTask?.status === 'paused';

  const { data: statusUpdate } = usePolling<TaskStatusUpdate>({
    fetcher: () => getTaskStatus(selectedTaskId!),
    interval: 1500,
    enabled: !!selectedTaskId && isSelectedTaskActive,
    shouldStop: (data) =>
      data.status === 'completed' || data.status === 'failed' || data.status === 'cancelled' || data.status === 'paused',
    resetKey: selectedTaskId,
  });

  // Fetch status once for completed tasks to get messages history
  const { data: completedTaskStatus } = useQuery({
    queryKey: ['taskStatus', selectedTaskId],
    queryFn: () => getTaskStatus(selectedTaskId!),
    enabled: !!selectedTaskId && isSelectedTaskCompleted,
    staleTime: Infinity, // Don't refetch since completed tasks don't change
  });

  // Fetch log file for completed tasks — authoritative message source that survives page refresh
  const { data: logData } = useQuery({
    queryKey: ['taskLogs', selectedTaskId],
    queryFn: () => getTaskLogs(selectedTaskId!),
    enabled: !!selectedTaskId && isSelectedTaskCompleted,
    staleTime: Infinity,
  });

  // Poll plan — starts once task is no longer pending (use live statusUpdate to avoid
  // waiting for selectedTask to be refetched), stops when terminal.
  const effectivePlanStatus = statusUpdate?.status ?? selectedTask?.status;
  const { data: planData } = usePolling<PlanResponse>({
    fetcher: () => getTaskPlan(selectedTaskId!),
    interval: 2000,
    enabled: !!selectedTaskId && !!effectivePlanStatus && effectivePlanStatus !== 'pending',
    shouldStop: () => isSelectedTaskCompleted,
    resetKey: selectedTaskId,
  });
  const planItems: PlanItem[] = planData?.items ?? [];

  // Create task mutation
  const createMutation = useMutation({
    mutationFn: createTask,
    onSuccess: (task) => {
      setSelectedTaskId(task.id);
      setInputValue('');
      setUploadedFile(null);
      setUserScrolledUp(false);
      if (fileInputRef.current) {
        fileInputRef.current.value = '';
      }
      refetchTasks();
    },
  });

  // Handle file selection
  const handleFileSelect = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;

    setIsUploading(true);
    try {
      const result = await uploadFile(file);
      setUploadedFile(result);
    } catch (err) {
      console.error('Upload failed:', err);
    } finally {
      setIsUploading(false);
    }
  };

  const handleRemoveFile = () => {
    setUploadedFile(null);
    if (fileInputRef.current) {
      fileInputRef.current.value = '';
    }
  };

  // Delete task mutation
  const deleteMutation = useMutation({
    mutationFn: deleteTask,
    onSuccess: (_, deletedTaskId) => {
      if (selectedTaskId === deletedTaskId) {
        setSelectedTaskId(null);
      }
      refetchTasks();
    },
  });

  // Cancel/Stop task mutation — uses cancel endpoint (keeps session, just marks cancelled)
  const cancelMutation = useMutation({
    mutationFn: cancelTask,
    onSuccess: () => {
      refetchTasks();
      refetchSelectedTask();
    },
  });

  // Pause task mutation
  const pauseMutation = useMutation({
    mutationFn: pauseTask,
    onSuccess: () => {
      refetchTasks();
      refetchSelectedTask();
    },
  });

  // Resume task mutation
  const resumeMutation = useMutation({
    mutationFn: resumeTask,
    onSuccess: () => {
      // Clear cached messages for this task since it's starting a fresh run
      if (selectedTaskId) {
        messagesCacheRef.current.delete(selectedTaskId);
      }
      setAccumulatedMessages([]);
      refetchTasks();
      refetchSelectedTask();
    },
  });

  // Handle scroll - detect if user scrolled up (with throttling)
  const scrollTimeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const handleScroll = useCallback(() => {
    if (scrollTimeoutRef.current) return; // Throttle scroll events

    scrollTimeoutRef.current = setTimeout(() => {
      const container = messagesContainerRef.current;
      if (container) {
        const { scrollTop, scrollHeight, clientHeight } = container;
        const isNearBottom = scrollHeight - scrollTop - clientHeight < 100;
        setUserScrolledUp(!isNearBottom);
      }
      scrollTimeoutRef.current = null;
    }, 100);
  }, []);

  // Auto-scroll only when running and user hasn't scrolled up
  useEffect(() => {
    if (isSelectedTaskActive && !userScrolledUp) {
      const container = messagesContainerRef.current;
      if (container) {
        // Use requestAnimationFrame for smooth scrolling without jank
        requestAnimationFrame(() => {
          // Double-check scroll position right before scrolling to avoid
          // race condition with throttled scroll detection
          const { scrollTop, scrollHeight, clientHeight } = container;
          const isNearBottom = scrollHeight - scrollTop - clientHeight < 200;
          if (isNearBottom) {
            container.scrollTop = container.scrollHeight;
          }
        });
      }
    }
  }, [statusUpdate?.messages, statusUpdate?.recent_logs, isSelectedTaskActive, userScrolledUp]);

  // Reset scroll state, accumulated messages, and plan panel when switching tasks
  useEffect(() => {
    setUserScrolledUp(false);
    setPlanPanelOpen(true);
    // Restore cached messages for this task instead of resetting to empty
    const cached = selectedTaskId ? (messagesCacheRef.current.get(selectedTaskId) ?? []) : [];
    setAccumulatedMessages(cached);
  }, [selectedTaskId]);

  // Accumulate messages from status updates - merge new messages into accumulated
  useEffect(() => {
    if (statusUpdate?.messages && statusUpdate.messages.length > 0) {
      setAccumulatedMessages(prev => {
        // Create a map of existing messages by content hash for deduplication
        const existingContents = new Set(prev.map(m => m.content));
        const newMessages = statusUpdate.messages.filter(
          (m: Message) => !existingContents.has(m.content)
        );
        if (newMessages.length > 0) {
          const updated = [...prev, ...newMessages];
          // Persist to per-task cache so switching back restores full history
          if (selectedTaskId) {
            messagesCacheRef.current.set(selectedTaskId, updated);
          }
          return updated;
        }
        return prev;
      });
    }
  }, [statusUpdate?.messages, selectedTaskId]);

  // Refresh when status changes to a terminal state (including paused)
  useEffect(() => {
    if (statusUpdate?.status === 'completed' || statusUpdate?.status === 'failed' || statusUpdate?.status === 'cancelled' || statusUpdate?.status === 'paused') {
      refetchTasks();
      refetchSelectedTask();
    }
  }, [statusUpdate?.status, refetchTasks, refetchSelectedTask]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputValue.trim() || createMutation.isPending || isAnyTaskRunning || isUploading) return;

    createMutation.mutate({
      task_description: inputValue,
      config_path: configPath || configData?.default || 'config/agent_web_demo.yaml',
      file_id: uploadedFile?.file_id,
    });
  };

  const handleNewChat = () => {
    setSelectedTaskId(null);
    setInputValue('');
  };

  const handleShare = async () => {
    if (!selectedTask) return;
    setIsSharing(true);
    try {
      let logData = null;
      try { logData = await getTaskLogs(selectedTask.id); } catch { /* logs may be unavailable */ }
      const html = generateShareHTML({
        task: selectedTask,
        messages,
        currentStatus,
        planItems,
        logData,
      });
      const blob = new Blob([html], { type: 'text/html;charset=utf-8' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      const slug = selectedTask.task_description.slice(0, 40).replace(/[^\w一-鿿]/g, '_');
      const date = new Date().toISOString().slice(0, 10);
      a.href = url;
      a.download = `eulerflow_${slug}_${date}.html`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } finally {
      setIsSharing(false);
    }
  };

  const handleDeleteTask = (taskId: string) => {
    if (confirm('删除这次研究会话？')) {
      deleteMutation.mutate(taskId);
    }
  };

  const handleStopTask = () => {
    if (runningTask) {
      cancelMutation.mutate(runningTask.id);
    }
  };

  const handlePauseTask = () => {
    if (runningTask) {
      pauseMutation.mutate(runningTask.id);
    }
  };

  const handleResumeTask = () => {
    if (selectedTask?.status === 'paused') {
      resumeMutation.mutate(selectedTask.id);
    }
  };

  // For running tasks, use statusUpdate; for completed tasks, use selectedTask
  const currentStatus = isSelectedTaskActive ? (statusUpdate || selectedTask) : selectedTask;
  // Message source priority:
  //   running  → accumulatedMessages (live polling)
  //   finished → logData.agent_states (persistent, survives page refresh)
  //   fallback → accumulatedMessages (same session, log not yet loaded)
  //   fallback → completedTaskStatus.messages (legacy, may be incomplete)
  const messages = (() => {
    if (isSelectedTaskActive) {
      return accumulatedMessages;
    }
    if (logData?.agent_states && Object.keys(logData.agent_states).length > 0) {
      return buildChronologicalMessages(logData.agent_states, logData.step_logs ?? []);
    }
    if (accumulatedMessages.length > 0) {
      return accumulatedMessages;
    }
    return completedTaskStatus?.messages || [];
  })();
  const trajectoryMessages = filterVisibleTrajectoryMessages(messages);

  return (
    <>
    <div className="flex h-screen overflow-hidden bg-[var(--euler-paper)] text-[var(--euler-ink)]">
      {/* Left Sidebar */}
      <div
        style={{ width: sidebarOpen ? leftWidth : 0 }}
        className="flex-shrink-0 overflow-hidden border-r border-[#ded4c6] bg-[#fbf7ef]/95 shadow-[0_10px_30px_rgba(39,35,31,0.08)] backdrop-blur"
      >
        <div className="flex h-full flex-col p-3">
          <div className="mb-3 flex items-center gap-3 px-2 py-2">
            <img src="/north_star_researcher_logo.svg" alt="欧拉" className="h-9 w-9 rounded-xl shadow-[0_10px_30px_rgba(39,35,31,0.08)]" />
            <div className="min-w-0">
              <div className="text-sm font-semibold tracking-wide text-[var(--euler-ink)]">欧拉</div>
              <div className="text-xs text-[#7d746a]">EulerFlow</div>
            </div>
          </div>
          {/* New Chat Button */}
          <button
            onClick={handleNewChat}
            disabled={isAnyTaskRunning}
            className={`mb-3 flex w-full items-center gap-3 rounded-lg border px-3 py-2.5 text-sm transition-colors ${
              isAnyTaskRunning
                ? 'cursor-not-allowed border-[#e3dbd0] bg-[#eee8dc] text-[#aaa196]'
                : 'border-[#d8d0c4] bg-white/70 text-[var(--euler-graphite)] hover:border-[var(--euler-sage)] hover:bg-white'
            }`}
          >
            <Plus className="w-4 h-4" />
            <span>新建研究</span>
          </button>

          {/* Chat History */}
          <div className="flex-1 overflow-y-auto space-y-1">
            {taskList?.tasks.map((task) => (
              <div
                key={task.id}
                className={`group flex items-center gap-2 p-3 rounded-lg cursor-pointer transition-colors ${
                  selectedTaskId === task.id
                    ? 'border border-[#c9bca8] bg-[#efe7d9]'
                    : 'hover:bg-white/65'
                }`}
                onClick={() => setSelectedTaskId(task.id)}
              >
                <div className="flex-1 break-words text-sm leading-snug text-[var(--euler-graphite)]">
                  {task.task_description}
                </div>
                {(task.status === 'running' || task.status === 'pending') && (
                  <Loader2 className="h-3 w-3 animate-spin text-[var(--euler-copper)]" />
                )}
                {task.status === 'paused' && (
                  <span className="text-xs font-medium text-[var(--euler-copper)]">暂停</span>
                )}
                <button
                  onClick={(e) => {
                    e.stopPropagation();
                    handleDeleteTask(task.id);
                  }}
                  className="opacity-0 group-hover:opacity-100 p-1 hover:text-red-500 transition-all"
                >
                  <Trash2 className="w-4 h-4" />
                </button>
              </div>
            ))}
          </div>
        </div>
      </div>{/* end left sidebar */}

      {/* Left resize handle */}
      {sidebarOpen && (
        <ResizeHandle
          onMouseDown={(e) => {
            leftResizing.current = true;
            leftStartX.current = e.clientX;
            leftStartW.current = leftWidth;
            document.body.style.cursor = 'col-resize';
            document.body.style.userSelect = 'none';
          }}
        />
      )}

      {/* Main Content */}
      <div className="flex-1 flex flex-col">
        {/* Header */}
        <header className="flex min-h-[56px] items-center gap-3 border-b border-[#ded4c6] bg-[#fbf7ef]/90 px-4 py-2 backdrop-blur">
          <button
            onClick={() => setSidebarOpen(!sidebarOpen)}
            className="rounded-lg p-2 text-[#6f665d] transition-colors hover:bg-[#eee8dc]"
          >
            {sidebarOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
          </button>
          <HeaderWordmark />
          {currentStatus && (
            <div className="ml-auto flex items-center gap-3 text-sm">
              {(currentStatus.status === 'running' || currentStatus.status === 'pending') && (
                <>
                  <div className="flex items-center gap-2 text-[var(--euler-blue)]">
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>第 {currentStatus.current_turn} 轮 · {currentStatus.step_count} 步</span>
                  </div>
                  <button
                    onClick={handlePauseTask}
                    disabled={pauseMutation.isPending}
                    className="flex items-center gap-1.5 rounded-lg bg-[var(--euler-copper)] px-3 py-1.5 text-white transition-colors hover:bg-[#aa5635] disabled:opacity-50"
                  >
                    <svg className="w-3 h-3 fill-current" viewBox="0 0 24 24"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>
                    <span>暂停</span>
                  </button>
                  <button
                    onClick={handleStopTask}
                    disabled={cancelMutation.isPending}
                    className="flex items-center gap-1.5 rounded-lg border border-[#d8d0c4] bg-white/70 px-3 py-1.5 text-[var(--euler-graphite)] transition-colors hover:bg-white disabled:opacity-50"
                  >
                    <Square className="w-3 h-3 fill-current" />
                    <span>停止</span>
                  </button>
                </>
              )}
              {currentStatus.status === 'paused' && (
                <>
                  <span className="font-medium text-[var(--euler-copper)]">已暂停</span>
                  <button
                    onClick={handleResumeTask}
                    disabled={resumeMutation.isPending}
                    className="flex items-center gap-1.5 rounded-lg bg-[var(--euler-blue)] px-3 py-1.5 text-white transition-colors hover:bg-[#344b56] disabled:opacity-50"
                  >
                    <svg className="w-3 h-3 fill-current" viewBox="0 0 24 24"><polygon points="5,3 19,12 5,21"/></svg>
                    <span>继续</span>
                  </button>
                </>
              )}
              {currentStatus.status === 'completed' && (
                <span className="font-medium text-[var(--euler-sage)]">已完成</span>
              )}
              {currentStatus.status === 'failed' && (
                <span className="font-medium text-[var(--euler-copper)]">失败</span>
              )}
              {currentStatus.status === 'cancelled' && (
                <span className="font-medium text-[#7d746a]">已停止</span>
              )}
            </div>
          )}
          {/* Plan panel toggle — visible whenever a task is selected */}
          {selectedTaskId && (
            <button
              onClick={() => setPlanPanelOpen(o => !o)}
              title={planPanelOpen ? '隐藏研究计划' : '显示研究计划'}
              className="ml-auto rounded-lg p-2 text-[#7d746a] transition-colors hover:bg-[#eee8dc] hover:text-[var(--euler-ink)]"
            >
              <ClipboardList className="w-4 h-4" />
            </button>
          )}
          {/* Debug button — only when a task is selected */}
          {selectedTaskId && (
            <button
              onClick={() => setDebugOpen(true)}
              title="打开调试日志"
              className="rounded-lg p-2 text-[#8a8176] transition-colors hover:bg-[#eee8dc] hover:text-[var(--euler-ink)]"
            >
              <Bug className="w-4 h-4" />
            </button>
          )}
          {/* Share button — export current conversation as static HTML */}
          {selectedTaskId && (
            <button
              onClick={handleShare}
              disabled={isSharing}
              title="导出 HTML"
              className="rounded-lg p-2 text-[#8a8176] transition-colors hover:bg-[#eee8dc] hover:text-[var(--euler-ink)] disabled:opacity-50"
            >
              {isSharing ? <Loader2 className="w-4 h-4 animate-spin" /> : <Share2 className="w-4 h-4" />}
            </button>
          )}
        </header>

        {/* Content Area: messages + plan panel side-by-side */}
        <div className="flex flex-1 overflow-hidden">
          {/* Messages Area */}
          <div
            ref={messagesContainerRef}
            onScroll={handleScroll}
            className="flex-1 overflow-y-auto bg-transparent scroll-smooth overscroll-contain"
            style={{ willChange: 'scroll-position' }}
          >
          {!selectedTask ? (
            // Welcome Screen
            <div className="flex h-full flex-col items-center justify-center px-8 py-10">
              <div className="mb-7 flex flex-col items-center gap-5">
                <div className="flex items-center justify-center gap-4">
                  <img src="/north_star_researcher_logo.svg" alt="欧拉" className="h-16 w-16 rounded-2xl shadow-[0_24px_70px_rgba(39,35,31,0.12)]" />
                  <div className="text-left">
                    <p className="text-xs uppercase tracking-[0.38em] text-[var(--euler-sage)]">EulerFlow</p>
                    <h1 className="font-serif text-5xl leading-none text-[var(--euler-ink)]">欧拉</h1>
                  </div>
                </div>
                <div className="space-y-5 text-center">
                  <p className="text-[11px] leading-relaxed tracking-[0.18em] text-[#9a948c] sm:text-sm sm:tracking-[0.36em]">
                    探索 · 发现 · 照亮
                  </p>
                  <div className="flex items-center justify-center gap-3 text-[10px] uppercase tracking-[0.22em] text-[var(--euler-sage)] sm:gap-5 sm:text-sm sm:tracking-[0.42em]">
                    <span className="hidden h-px w-24 bg-[#d8d0c4] sm:block" />
                    <span className="text-[var(--euler-blue)]">✦</span>
                    <span>FOLLOW YOUR NORTH STAR</span>
                    <span className="text-[var(--euler-blue)]">✦</span>
                    <span className="hidden h-px w-24 bg-[#d8d0c4] sm:block" />
                  </div>
                </div>
              </div>
              <div className="mt-8 grid w-full max-w-3xl grid-cols-1 gap-3 sm:grid-cols-3">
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
          ) : (
            // Conversation View
            <div className="max-w-3xl mx-auto p-4 space-y-6">
              {/* User Question */}
              <MessageBubble
                role="user"
                content={selectedTask.task_description}
                fileInfo={selectedTask.file_info}
              />

              {/* Running state: Show all messages with thinking expanded */}
              {(currentStatus?.status === 'running' || currentStatus?.status === 'pending') && (
                <>
                  {trajectoryMessages.map((msg, index) => {
                    if (msg.role === 'system') return null;
                    const prevAgent = index > 0 ? trajectoryMessages[index - 1].agent_name : null;
                    const showLabel = msg.agent_name && msg.agent_name !== prevAgent;
                    const isMain = msg.agent_name === 'main_agent';
                    return (
                      <div key={index}>
                        {showLabel && (
                          <div className={`mb-1 flex w-fit items-center gap-2 rounded px-2 py-1 text-xs font-medium ${isMain ? 'bg-[#e6edf0] text-[var(--euler-blue)]' : 'bg-[#eee8dc] text-[var(--euler-copper)]'}`}>
                            <Bot className="w-3 h-3" />
                            {msg.agent_name}
                          </div>
                        )}
                        <MessageBubble role={msg.role} content={msg.content} isRunning={true} />
                      </div>
                    );
                  })}
                  <div className="flex items-start gap-4">
                    <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-white shadow-[0_10px_30px_rgba(39,35,31,0.08)]">
                      <img src="/north_star_researcher_logo.svg" alt="欧拉" className="h-8 w-8 rounded-full" />
                    </div>
                    <div className="flex-1">
                      <div className="flex items-center gap-2 text-[#7d746a]">
                        <Loader2 className="w-4 h-4 animate-spin" />
                        <span>正在推演...</span>
                      </div>
                      {statusUpdate?.recent_logs && statusUpdate.recent_logs.length > 0 && (
                        <div className="mt-3 space-y-2">
                          {statusUpdate.recent_logs.slice(-5).map((log, index) => (
                            <LogItem key={index} log={log as Record<string, unknown>} />
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </>
              )}

              {/* Completed state: Show collapsed thinking trajectory, then summary */}
              {currentStatus?.status === 'completed' && (
                <CompletedView
                  messages={trajectoryMessages}
                  finalAnswer={currentStatus.final_answer || undefined}
                  summary={currentStatus.summary || undefined}
                />
              )}

              {/* Error */}
              {currentStatus?.status === 'failed' && currentStatus.error_message && (
                <div className="flex items-start gap-4">
                  <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-[var(--euler-copper)]">
                    <Bot className="h-5 w-5 text-white" />
                  </div>
                  <div className="flex-1 rounded-lg border border-[#e3b9a4] bg-[#fff4ee] p-4">
                    <p className="mb-2 font-medium text-[var(--euler-copper)]">错误</p>
                    <pre className="whitespace-pre-wrap text-sm text-[#9d4d2d]">
                      {currentStatus.error_message}
                    </pre>
                  </div>
                </div>
              )}

              {/* Paused — show partial progress */}
              {currentStatus?.status === 'paused' && (
                <>
                  <CompletedView
                    messages={trajectoryMessages}
                    finalAnswer={undefined}
                    summary={undefined}
                  />
                  <div className="flex items-start gap-4">
                    <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-[var(--euler-copper)]">
                      <svg className="w-4 h-4 fill-white" viewBox="0 0 24 24"><rect x="6" y="4" width="4" height="16"/><rect x="14" y="4" width="4" height="16"/></svg>
                    </div>
                    <div className="flex-1 rounded-lg border border-[#d9c7a7] bg-[#fff8eb] p-4">
                      <p className="font-medium text-[var(--euler-copper)]">研究已暂停</p>
                      <p className="mt-1 text-sm text-[#8a6744]">
                        进度已保存，可继续恢复这条研究线索。
                      </p>
                    </div>
                  </div>
                </>
              )}

              {/* Cancelled */}
              {currentStatus?.status === 'cancelled' && (
                <div className="flex items-start gap-4">
                  <div className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full bg-[#8a8176]">
                    <Square className="w-4 h-4 text-white" />
                  </div>
                  <div className="flex-1 rounded-lg border border-[#ded4c6] bg-white/60 p-4">
                    <p className="text-[#7d746a]">研究任务已停止。</p>
                  </div>
                </div>
              )}

              <div ref={messagesEndRef} />
            </div>
          )}
          </div>{/* end messages area */}

          {/* Right resize handle + plan panel — always shown when task selected to avoid layout jump */}
          {selectedTaskId && planPanelOpen && (
            <>
              <ResizeHandle
                onMouseDown={(e) => {
                  rightResizing.current = true;
                  rightStartX.current = e.clientX;
                  rightStartW.current = rightWidth;
                  document.body.style.cursor = 'col-resize';
                  document.body.style.userSelect = 'none';
                }}
              />
              <div
                style={{ width: rightWidth }}
                className="flex flex-shrink-0 flex-col overflow-y-auto border-l border-[#ded4c6] bg-[#fbf7ef]/90"
              >
                {/* Close button row */}
                <div className="flex items-center justify-end px-2 pt-2 flex-shrink-0">
                  <button
                    onClick={() => setPlanPanelOpen(false)}
                    className="rounded p-1 text-[#8a8176] transition-colors hover:bg-[#eee8dc] hover:text-[var(--euler-ink)]"
                    title="隐藏计划"
                  >
                    <ChevronRight className="w-4 h-4" />
                  </button>
                </div>
                <div className="flex-1 overflow-y-auto">
                  <PlanPanel items={planItems} />
                </div>
              </div>
            </>
          )}
        </div>{/* end content row */}

        {/* Input Area */}
        <div className="border-t border-[#ded4c6] bg-[#fbf7ef]/90 p-4 backdrop-blur">
          <form onSubmit={handleSubmit} className="max-w-3xl mx-auto">
            {/* Config selector */}
            <div className="flex items-center gap-2 mb-2">
              <span className="flex-shrink-0 text-xs text-[#8a8176]">研究配置</span>
              <select
                value={configPath}
                onChange={(e) => setConfigPath(e.target.value)}
                disabled={isAnyTaskRunning}
                className={`min-w-0 flex-1 rounded border px-2 py-1 text-xs focus:outline-none ${
                  isAnyTaskRunning
                    ? 'cursor-not-allowed border-[#e3dbd0] bg-[#eee8dc] text-[#aaa196]'
                    : 'border-[#d8d0c4] bg-white/65 text-[#6f665d] hover:border-[var(--euler-sage)]'
                }`}
              >
                {configData?.configs.map((cfg) => (
                  <option key={cfg} value={cfg}>
                    {cfg.replace('config/', '').replace('.yaml', '')}
                  </option>
                ))}
              </select>
            </div>
            {/* Attached file display */}
            {uploadedFile && (
              <div className="mb-2 flex items-center gap-2 rounded-lg border border-[#d8d0c4] bg-white/55 p-2">
                <File className="h-4 w-4 text-[var(--euler-sage)]" />
                <span className="flex-1 truncate text-sm text-[var(--euler-graphite)]">{uploadedFile.file_name}</span>
                <span className="text-xs text-[#8a8176]">({uploadedFile.file_type})</span>
                <button
                  type="button"
                  onClick={handleRemoveFile}
                  className="rounded p-1 transition-colors hover:bg-[#eee8dc]"
                  title="移除文件"
                >
                  <X className="h-4 w-4 text-[#7d746a]" />
                </button>
              </div>
            )}
            <div className="relative flex items-end gap-2">
              {/* Hidden file input */}
              <input
                ref={fileInputRef}
                type="file"
                className="hidden"
                onChange={handleFileSelect}
                accept=".xlsx,.xls,.csv,.pdf,.doc,.docx,.txt,.json,.png,.jpg,.jpeg,.mp3,.wav,.mp4"
              />
              {/* Attachment button */}
              <button
                type="button"
                onClick={() => fileInputRef.current?.click()}
                disabled={isAnyTaskRunning || isUploading}
                className={`flex-shrink-0 rounded-xl border p-3 transition-colors ${
                  isAnyTaskRunning || isUploading
                    ? 'cursor-not-allowed border-[#e3dbd0] bg-[#eee8dc] text-[#aaa196]'
                    : 'border-[#d8d0c4] bg-white/75 text-[#7d746a] hover:border-[var(--euler-sage)] hover:bg-white hover:text-[var(--euler-ink)]'
                }`}
                title="附加文件"
              >
                {isUploading ? (
                  <Loader2 className="w-5 h-5 animate-spin" />
                ) : (
                  <Paperclip className="w-5 h-5" />
                )}
              </button>
              {/* Text input */}
              <div className="relative flex-1">
                <textarea
                  value={inputValue}
                  onChange={(e) => setInputValue(e.target.value)}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' && !e.shiftKey) {
                      e.preventDefault();
                      handleSubmit(e);
                    }
                  }}
                  placeholder={isAnyTaskRunning ? "请等待当前研究任务完成..." : "向欧拉描述你的研究问题、论文线索或计算目标..."}
                  disabled={isAnyTaskRunning}
                  rows={1}
                  className={`w-full resize-none rounded-xl border px-4 py-3 pr-12 shadow-[0_10px_30px_rgba(39,35,31,0.08)] focus:outline-none placeholder:text-[#a59b90] ${
                    isAnyTaskRunning
                      ? 'cursor-not-allowed border-[#e3dbd0] bg-[#eee8dc] text-[#8a8176]'
                      : 'border-[#d8d0c4] bg-white/85 text-[var(--euler-ink)] focus:border-[var(--euler-copper)] focus:ring-2 focus:ring-[rgba(198,106,66,0.16)]'
                  }`}
                  style={{ minHeight: '52px', maxHeight: '200px' }}
                />
                <button
                  type="submit"
                  disabled={!inputValue.trim() || createMutation.isPending || isAnyTaskRunning || isUploading}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg bg-[var(--euler-ink)] p-2 text-white transition-colors hover:bg-[var(--euler-copper)] disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {createMutation.isPending ? (
                    <Loader2 className="w-4 h-4 animate-spin" />
                  ) : (
                    <Send className="w-4 h-4" />
                  )}
                </button>
              </div>
            </div>
            <p className="mt-2 text-center text-xs text-[#8a8176]">
              欧拉会给出推理与证据链，关键结论仍需研究者复核。
            </p>
          </form>
        </div>
      </div>
    </div>
    {/* Debug overlay */}
    {debugOpen && selectedTaskId && (
      <DebugPanel
        taskId={selectedTaskId}
        isRunning={isSelectedTaskActive}
        onClose={() => setDebugOpen(false)}
      />
    )}
    </>
  );
}

// Drag handle between resizable panels
function HeaderWordmark() {
  return (
    <div className="flex min-w-0 items-center gap-2.5" aria-label="EulerFlow">
      <div className="flex items-center gap-1.5 sm:gap-2" aria-hidden="true">
        <WordmarkLetters letters={['E', 'U', 'L']} />
        <PolarisStar />
        <WordmarkLetters letters={['E', 'R', 'F', 'L', 'O', 'W']} />
      </div>
      <span className="hidden rounded-full border border-[#d8d0c4] bg-white/50 px-2 py-0.5 text-[11px] text-[#7d746a] lg:inline">
        Scientific Research OS
      </span>
    </div>
  );
}

function WordmarkLetters({ letters }: { letters: string[] }) {
  return (
    <span className="flex items-center gap-1.5 font-serif text-[1rem] font-medium leading-none text-[var(--euler-blue)] sm:gap-2 sm:text-[1.08rem]">
      {letters.map((letter, index) => (
        <span key={`${letter}-${index}`} className="block">
          {letter}
        </span>
      ))}
    </span>
  );
}

function PolarisStar() {
  return (
    <svg
      className="h-5 w-5 flex-shrink-0 sm:h-6 sm:w-6"
      viewBox="-24 -24 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-hidden="true"
    >
      <path
        d="M0 -23L3.2 -3.2L22 0L3.2 3.2L0 23L-3.2 3.2L-22 0L-3.2 -3.2L0 -23Z"
        fill="#405B68"
      />
      <path
        d="M0 -14.5L1.9 -1.9L14.5 0L1.9 1.9L0 14.5L-1.9 1.9L-14.5 0L-1.9 -1.9L0 -14.5Z"
        fill="#D9C7A7"
      />
      <path
        d="M0 -18V18M-18 0H18M-12.8 -12.8L12.8 12.8M12.8 -12.8L-12.8 12.8"
        stroke="#405B68"
        strokeWidth="0.7"
        strokeLinecap="round"
        opacity="0.34"
      />
      <path
        d="M0 -6.5L1 -1L6.5 0L1 1L0 6.5L-1 1L-6.5 0L-1 -1L0 -6.5Z"
        fill="#FFF7D6"
      />
    </svg>
  );
}

function ResizeHandle({ onMouseDown }: { onMouseDown: (e: React.MouseEvent) => void }) {
  return (
    <div
      className="w-1 flex-shrink-0 cursor-col-resize group relative z-10"
      onMouseDown={onMouseDown}
    >
      <div className="absolute inset-y-0 left-0 w-1 bg-transparent transition-colors duration-100 group-hover:bg-[var(--euler-sage)] active:bg-[var(--euler-copper)]" />
    </div>
  );
}

// Convert a raw agent message content block (string or Claude API array) to the
// XML-tagged string format that parseMessageContent expects.
function agentContentToString(content: unknown): string {
  if (typeof content === 'string') return content;
  if (Array.isArray(content)) {
    return content.map(item => {
      if (typeof item !== 'object' || item === null) return String(item);
      const o = item as Record<string, unknown>;
      if (o.type === 'text') return String(o.text ?? '');
      if (o.type === 'thinking') return `<think>${o.thinking}</think>`;
      if (o.type === 'tool_use') {
        const args = JSON.stringify(o.input ?? {}, null, 2);
        return `<use_mcp_tool><tool_name>${o.name}</tool_name><arguments>${args}</arguments></use_mcp_tool>`;
      }
      if (o.type === 'tool_result') {
        const c = o.content;
        return typeof c === 'string' ? c : JSON.stringify(c);
      }
      return '';
    }).filter(Boolean).join('\n');
  }
  return String(content);
}

function isInternalPromptMessage(content: string): boolean {
  const text = content.trim();
  return (
    text.includes('EXECUTION MODEL') ||
    text.includes('You are a research orchestrator') ||
    text.includes('You are a research worker executing a focused subtask') ||
    text.includes('## Research Plan') ||
    text.includes('### Execution Sequence')
  );
}

function filterVisibleTrajectoryMessages(messages: Message[]): Message[] {
  let firstMainUserSkipped = false;

  return messages.filter((msg) => {
    if (msg.role !== 'user') return true;

    const isMainUser = !msg.agent_name || msg.agent_name === 'main_agent';
    if (isMainUser && !firstMainUserSkipped) {
      firstMainUserSkipped = true;
      return false;
    }

    return !isInternalPromptMessage(msg.content);
  });
}

// Build messages in chronological order using step_logs to determine where worker invocations
// occur relative to main_agent turns.
function buildChronologicalMessages(
  agentStates: Record<string, AgentStateEntry>,
  stepLogs: StepLog[]
): Message[] {
  const mainHistory = agentStates['main_agent']?.state?.message_history ?? [];
  const workerNames = Object.keys(agentStates).filter(k => k !== 'main_agent');

  const toMsg = (m: { role: string; content: unknown }, agentName: string): Message => ({
    role: m.role,
    content: agentContentToString(m.content),
    agent_name: agentName,
  });

  if (workerNames.length === 0) {
    return filterVisibleTrajectoryMessages(mainHistory.map(m => toMsg(m, 'main_agent')));
  }

  // Find first worker span_start seq from step_logs
  let workerStartSeq: number | null = null;
  for (const log of stepLogs) {
    if (log.type !== 'span_start') continue;
    const path = (log as { path?: string }).path ?? '';
    if (workerNames.some(wn => path.endsWith(`(${wn}).run`))) {
      workerStartSeq = log.seq;
      break;
    }
  }

  // All worker messages (one flat list for now — handles single invocation correctly)
  const workerMsgs: Message[] = workerNames.flatMap(wn =>
    (agentStates[wn]?.state?.message_history ?? []).map(m => toMsg(m, wn))
  );

  if (workerStartSeq === null) {
    // No worker span found in step_logs — fallback: main_agent then workers
    return filterVisibleTrajectoryMessages([...mainHistory.map(m => toMsg(m, 'main_agent')), ...workerMsgs]);
  }

  // Count completed main_agent LLM calls before the worker invocation
  const preCount = stepLogs.filter(log => {
    if (log.type !== 'span_end' || log.seq >= workerStartSeq!) return false;
    const path = (log as { path?: string }).path ?? '';
    return (
      path.includes('main_agent') &&
      !workerNames.some(wn => path.includes(wn)) &&
      (path.includes('create_message') || path.includes('Client'))
    );
  }).length;

  // Split index in mainHistory:
  // Layout (system present): [sys(0), user(1), asst(2), user(3), asst(4), ...]
  //   After N LLM calls: show [0..2N] → splitIdx = 2N+1
  // Layout (no system): [user(0), asst(1), user(2), asst(3), ...]
  //   After N LLM calls: show [0..2N-1] → splitIdx = 2N
  const hasSystem = mainHistory[0]?.role === 'system';
  const splitIdx = Math.min(
    hasSystem ? 1 + 2 * preCount : 2 * preCount,
    mainHistory.length
  );

  return filterVisibleTrajectoryMessages([
    ...mainHistory.slice(0, splitIdx).map(m => toMsg(m, 'main_agent')),
    ...workerMsgs,
    ...mainHistory.slice(splitIdx).map(m => toMsg(m, 'main_agent')),
  ]);
}

// Parse content to extract thinking blocks, tool calls, and regular text
interface ParsedContent {
  thinking: string | null;
  toolCalls: Array<{ name: string; args: string; result?: string }>;
  text: string;
}

function parseMessageContent(content: string): ParsedContent {
  let thinking: string | null = null;
  const toolCalls: Array<{ name: string; args: string; result?: string }> = [];
  let text = content;

  // Extract thinking block - handle both complete and incomplete (streaming/truncated) cases
  // Case 1: Complete <think>...</think> block
  const completeThinkMatch = text.match(/<think>([\s\S]*?)<\/think>/i);
  if (completeThinkMatch) {
    thinking = completeThinkMatch[1].trim();
    text = text.replace(/<think>[\s\S]*?<\/think>/gi, '').trim();
  } else {
    // Case 2: Incomplete - starts with <think> but no closing tag (streaming/truncated)
    const incompleteThinkMatch = text.match(/^<think>([\s\S]*)$/i);
    if (incompleteThinkMatch) {
      thinking = incompleteThinkMatch[1].trim();
      text = '';
    } else {
      // Case 3: Has <think> somewhere but no closing tag
      const partialThinkMatch = text.match(/<think>([\s\S]*)$/i);
      if (partialThinkMatch) {
        thinking = partialThinkMatch[1].trim();
        text = text.replace(/<think>[\s\S]*$/i, '').trim();
      }
    }
  }

  // Extract tool calls - MCP format: <use_mcp_tool>...</use_mcp_tool>
  // Complete tool calls with closing tag
  const mcpToolRegex = /<use_mcp_tool[^>]*>\s*<server_name[^>]*>(.*?)<\/server_name>\s*<tool_name[^>]*>(.*?)<\/tool_name>\s*<arguments[^>]*>\s*([\s\S]*?)\s*<\/arguments>\s*<\/use_mcp_tool>/gi;
  let match: RegExpExecArray | null;
  while ((match = mcpToolRegex.exec(text)) !== null) {
    const serverName = match[1].trim();
    const toolName = match[2].trim();
    const args = match[3].trim();
    toolCalls.push({
      name: serverName ? `${serverName} → ${toolName}` : toolName,
      args
    });
  }
  text = text.replace(/<use_mcp_tool[^>]*>[\s\S]*?<\/use_mcp_tool>/gi, '').trim();

  // Incomplete MCP tool calls (streaming/truncated) - no closing </use_mcp_tool>
  const incompleteMcpRegex = /<use_mcp_tool[^>]*>\s*(?:<server_name[^>]*>(.*?)<\/server_name>)?\s*(?:<tool_name[^>]*>(.*?)<\/tool_name>)?\s*(?:<arguments[^>]*>\s*([\s\S]*))?$/gi;
  while ((match = incompleteMcpRegex.exec(text)) !== null) {
    const serverName = match[1]?.trim() || '';
    const toolName = match[2]?.trim() || 'pending...';
    const args = match[3]?.trim() || '';
    if (serverName || toolName !== 'pending...') {
      toolCalls.push({
        name: serverName ? `${serverName} → ${toolName}` : toolName,
        args: args || '(loading...)'
      });
    }
  }
  text = text.replace(/<use_mcp_tool[^>]*>[\s\S]*$/gi, '').trim();

  // Tool result blocks
  const toolResultRegex = /<tool_result>\s*(\w+):\s*([\s\S]*?)<\/tool_result>/gi;
  let resultMatch: RegExpExecArray | null;
  while ((resultMatch = toolResultRegex.exec(text)) !== null) {
    const toolName = resultMatch[1];
    const toolResult = resultMatch[2].trim();
    const existingTool = toolCalls.find(t => t.name.includes(toolName));
    if (existingTool) {
      existingTool.result = toolResult;
    } else {
      toolCalls.push({ name: toolName, args: '', result: toolResult });
    }
  }
  text = text.replace(/<tool_result>[\s\S]*?<\/tool_result>/gi, '').trim();

  return { thinking, toolCalls, text };
}

// Thinking section - foldable with 2-line preview (for running state)
function ThinkingSection({ content, defaultExpanded = false }: { content: string; defaultExpanded?: boolean }) {
  const [isExpanded, setIsExpanded] = useState(defaultExpanded);

  // Get first 2 lines for preview
  const lines = content.split('\n');
  const preview = lines.slice(0, 2).join('\n');
  const hasMore = lines.length > 2 || preview.length < content.length;

  return (
    <div className="overflow-hidden rounded-lg border border-[#ded4c6] bg-white/65">
      <button
        onClick={() => setIsExpanded(!isExpanded)}
        className="flex w-full items-center gap-2 px-3 py-2 text-sm font-medium text-[var(--euler-graphite)] transition-colors hover:bg-[#f2eadf]"
      >
        {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
        <Brain className="w-4 h-4" />
        <span>推理</span>
      </button>
      <div className="overflow-hidden border-t border-[#ded4c6] bg-[#fbf7ef]/70 px-3 py-2">
        <pre className={`whitespace-pre-wrap text-sm leading-relaxed text-[#5f574f] ${!isExpanded ? 'line-clamp-2 overflow-hidden' : ''}`} style={{ wordBreak: 'break-word', overflowWrap: 'anywhere' }}>
          {isExpanded ? content : preview}
        </pre>
        {!isExpanded && hasMore && (
          <span className="text-xs text-[#8a8176]">...</span>
        )}
      </div>
    </div>
  );
}

// Summary section header (for completed state)
function SummaryHeader() {
  return (
    <div className="flex items-center justify-center gap-2 rounded-lg border border-[#c7d4cb] bg-[#eef4ef] py-2 text-sm font-medium text-[var(--euler-sage)]">
      <CheckCircle className="w-4 h-4" />
      <span>研究结论</span>
    </div>
  );
}

// Completed view - handles all parsing and displays thinking trajectory + summary
function CompletedView({
  messages,
  finalAnswer,
  summary
}: {
  messages: Message[];
  finalAnswer?: string;
  summary?: string;
}) {
  const [isExpanded, setIsExpanded] = useState(false);

  // Check if there's any content to show in the trajectory
  const hasThinkingContent = messages.some(msg => {
    if (msg.role === 'user') return msg.content.trim().length > 0;
    const parsed = parseMessageContent(msg.content);
    return parsed.thinking || parsed.toolCalls.length > 0 || parsed.text;
  });

  // Parse final answer and summary
  const parsedFinalAnswer = finalAnswer ? parseMessageContent(finalAnswer) : null;
  const parsedSummary = summary ? parseMessageContent(summary) : null;

  // Check if final answer or summary has thinking
  const hasThinkingInAnswer = !!parsedFinalAnswer?.thinking || !!parsedSummary?.thinking;

  // Get clean content without think tags
  const cleanFinalAnswer = parsedFinalAnswer?.text || '';
  const cleanSummary = parsedSummary?.text || '';
  // When final_answer falls back to summary_text they're identical — show only one
  const showFinalAnswer = cleanFinalAnswer && cleanFinalAnswer !== cleanSummary;

  return (
    <>
      {/* Thinking Trajectory - collapsed by default, transparent/borderless style */}
      {(hasThinkingContent || hasThinkingInAnswer) && (
        <div>
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="flex w-full items-center justify-center gap-2 px-4 py-2 text-sm font-medium text-[#7d746a] transition-colors hover:text-[var(--euler-ink)]"
          >
            <List className="w-4 h-4" />
            <span>{isExpanded ? '收起' : '展开'}推理轨迹</span>
            {isExpanded ? <ChevronDown className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
          </button>
          {isExpanded && (
            <div className="space-y-6 pt-4">
              {/* Render each message with full ThinkingSection and ToolCallDisplay */}
              {messages.map((msg, index) => {
                const prevAgent = index > 0 ? messages[index - 1].agent_name : null;
                const showLabel = msg.agent_name && msg.agent_name !== prevAgent;
                const isMain = msg.agent_name === 'main_agent';

                if (msg.role === 'system') return null;

                if (msg.role === 'user') {
                  const trimmed = msg.content.trim();
                  if (!trimmed) return null;
                  return (
                    <div key={index}>
                      {showLabel && (
                        <div className={`mb-2 flex w-fit items-center gap-2 rounded px-2 py-1 text-xs font-medium ${isMain ? 'bg-[#e6edf0] text-[var(--euler-blue)]' : 'bg-[#eee8dc] text-[var(--euler-copper)]'}`}>
                          <Bot className="w-3 h-3" />
                          {msg.agent_name}
                        </div>
                      )}
                      <div className="border-l-2 border-[#ded4c6] pl-2">
                        <SmartTextContent content={trimmed} />
                      </div>
                    </div>
                  );
                }
                const parsed = parseMessageContent(msg.content);
                const hasAnyContent = parsed.thinking || parsed.toolCalls.length > 0 || parsed.text;
                if (!hasAnyContent) return null;

                return (
                  <div key={index} className="space-y-3">
                    {showLabel && (
                      <div className={`flex w-fit items-center gap-2 rounded px-2 py-1 text-xs font-medium ${isMain ? 'bg-[#e6edf0] text-[var(--euler-blue)]' : 'bg-[#eee8dc] text-[var(--euler-copper)]'}`}>
                        <Bot className="w-3 h-3" />
                        {msg.agent_name}
                      </div>
                    )}
                    {/* Thinking section - same style as running state */}
                    {parsed.thinking && (
                      <ThinkingSection content={parsed.thinking} defaultExpanded={false} />
                    )}

                    {/* Tool calls - same style as running state */}
                    {parsed.toolCalls.length > 0 && (
                      <div className="space-y-3">
                        {parsed.toolCalls.map((tool, idx) => (
                          <ToolCallDisplay key={idx} tool={tool} />
                        ))}
                      </div>
                    )}

                    {/* Text content - show any non-thinking, non-tool text */}
                    {parsed.text && (
                      <SmartTextContent content={parsed.text} />
                    )}
                  </div>
                );
              })}

              {/* Thinking from final answer */}
              {parsedFinalAnswer?.thinking && (
                <ThinkingSection content={parsedFinalAnswer.thinking} defaultExpanded={false} />
              )}

              {/* Thinking from summary */}
              {parsedSummary?.thinking && (
                <ThinkingSection content={parsedSummary.thinking} defaultExpanded={false} />
              )}
            </div>
          )}
        </div>
      )}

      {/* Summary Header */}
      <SummaryHeader />

      {/* Final Answer - parsed to remove think tags */}
      {showFinalAnswer && (
        <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
          <MarkdownRenderer content={cleanFinalAnswer} />
        </div>
      )}

      {/* Detailed Report - parsed to remove think tags */}
      {cleanSummary && (
        <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
          <MarkdownRenderer content={cleanSummary} />
        </div>
      )}
    </>
  );
}

function MessageBubble({ role, content, isAnswer, fileInfo, isRunning }: { role: string; content: string; isAnswer?: boolean; fileInfo?: FileInfo | null; isRunning?: boolean }) {
  const isUser = role === 'user';
  const parsed = isUser ? null : parseMessageContent(content);

  return (
    <div className="flex items-start gap-4">
      <div className={`flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-full ${
        isUser ? 'bg-[var(--euler-graphite)]' : 'bg-white shadow-[0_10px_30px_rgba(39,35,31,0.08)]'
      }`}>
        {isUser ? (
          <span className="text-sm font-medium text-white">U</span>
        ) : (
          <img src="/north_star_researcher_logo.svg" alt="欧拉" className="h-8 w-8 rounded-full" />
        )}
      </div>
      <div className={`flex-1 space-y-3 ${isAnswer ? 'rounded-lg border border-[#c7d4cb] bg-[#eef4ef] p-4' : ''}`}>
        {/* Display attached file for user messages */}
        {isUser && fileInfo && (
          <div className="inline-flex items-center gap-2 rounded-lg border border-[#d8d0c4] bg-white/55 px-3 py-1.5">
            <File className="w-4 h-4 text-[var(--euler-sage)]" />
            <span className="text-sm text-[var(--euler-graphite)]">{fileInfo.file_name}</span>
            <span className="text-xs text-[#8a8176]">({fileInfo.file_type})</span>
          </div>
        )}

        {/* For user messages, use SmartTextContent to handle embedded search results */}
        {isUser && (
          <SmartTextContent content={content} />
        )}

        {/* For assistant messages, show parsed content */}
        {!isUser && parsed && (
          <>
            {/* Thinking section - expanded during running, foldable when not */}
            {parsed.thinking && (
              <ThinkingSection content={parsed.thinking} defaultExpanded={isRunning} />
            )}

            {/* Tool calls - clean display */}
            {parsed.toolCalls.length > 0 && (
              <div className="space-y-3">
                {parsed.toolCalls.map((tool, idx) => (
                  <ToolCallDisplay key={idx} tool={tool} />
                ))}
              </div>
            )}

            {/* Main text content - with smart detection for search results */}
            {parsed.text && (
              <SmartTextContent content={parsed.text} />
            )}
          </>
        )}
      </div>
    </div>
  );
}

// Smart text content - detects and formats search results in text
function SmartTextContent({ content }: { content: string }) {
  // Try to detect if the content is or contains search result JSON
  const parseSearchResults = (text: string): { results: Array<{ title?: string; link?: string; url?: string; snippet?: string }> | null; remainingText: string } => {
    // Try to find JSON in the text
    const jsonMatch = text.match(/\{[\s\S]*"organic"[\s\S]*\}/);
    if (jsonMatch) {
      try {
        const parsed = JSON.parse(jsonMatch[0]);
        if (parsed.organic && Array.isArray(parsed.organic)) {
          const remainingText = text.replace(jsonMatch[0], '').trim();
          return { results: parsed.organic, remainingText };
        }
      } catch {
        // Not valid JSON
      }
    }

    // Try other formats
    const altJsonMatch = text.match(/\{[\s\S]*"organic_results"[\s\S]*\}/) || text.match(/\{[\s\S]*"results"[\s\S]*\}/);
    if (altJsonMatch) {
      try {
        const parsed = JSON.parse(altJsonMatch[0]);
        const results = parsed.organic_results || parsed.results;
        if (Array.isArray(results)) {
          const remainingText = text.replace(altJsonMatch[0], '').trim();
          return { results, remainingText };
        }
      } catch {
        // Not valid JSON
      }
    }

    return { results: null, remainingText: text };
  };

  const { results: searchResults, remainingText } = parseSearchResults(content);

  if (searchResults && searchResults.length > 0) {
    return (
      <div className="space-y-4">
        {/* Render remaining text if any */}
        {remainingText && (
          <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
            <MarkdownRenderer content={remainingText} />
          </div>
        )}

        {/* Render search results */}
        <div className="space-y-2">
          <div className="flex items-center gap-1.5 text-xs text-[#8a8176]">
            <List className="w-3 h-3" />
            <span>找到 {searchResults.length} 条结果</span>
          </div>
          <div className="flex flex-col gap-1.5">
            {searchResults.slice(0, 10).map((result, idx) => {
              const resultUrl = result.link || result.url || '';
              let faviconUrl = '';
              if (resultUrl) {
                try {
                  const domain = new URL(resultUrl).hostname;
                  faviconUrl = `https://www.google.com/s2/favicons?domain=${domain}&sz=32`;
                } catch {
                  // Invalid URL
                }
              }
              return (
                <a
                  key={idx}
                  href={resultUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex max-w-full items-center gap-2 rounded-lg bg-white/65 px-2 py-1 text-sm text-[#6f665d] transition-colors hover:bg-[#eee8dc]"
                  title={result.snippet || result.title}
                >
                  {faviconUrl ? (
                    <img src={faviconUrl} alt={result.title || ''} className="h-4 w-4 flex-shrink-0 rounded-full bg-[#eee8dc] shadow" onError={(e) => {
                      (e.target as HTMLImageElement).style.display = 'none';
                    }} />
                  ) : (
                    <Globe className="h-4 w-4 flex-shrink-0 text-[var(--euler-sage)]" />
                  )}
                  <span className="truncate flex-1">{result.title || resultUrl}</span>
                </a>
              );
            })}
          </div>
        </div>
      </div>
    );
  }

  // No search results detected, render as normal markdown
  return (
    <div className="prose prose-sm max-w-none text-[var(--euler-graphite)]">
      <MarkdownRenderer content={content} />
    </div>
  );
}

// Clean tool call display - mimics the nice format in screenshots
function ToolCallDisplay({ tool }: { tool: { name: string; args: string; result?: string } }) {
  const [isExpanded, setIsExpanded] = useState(false);

  // Parse tool info to create user-friendly display
  const getToolDisplay = (): { icon: React.ReactNode; action: string; detail: string; type: string } => {
    const toolName = tool.name.toLowerCase();
    let args: Record<string, unknown> = {};
    try {
      args = JSON.parse(tool.args);
    } catch {
      // args might not be valid JSON
    }

    // Search tool
    if (toolName.includes('search') || toolName.includes('google')) {
      const query = args.query || args.search_query || args.q || '';
      return {
        icon: <Search className="w-4 h-4 text-[var(--euler-blue)]" />,
        action: '检索',
        detail: `"${query}"`,
        type: 'search'
      };
    }

    // Read/scrape webpage tool
    if (toolName.includes('scrape') || toolName.includes('read') || toolName.includes('fetch') || toolName.includes('browse')) {
      const url = args.url || args.webpage_url || args.link || '';
      return {
        icon: <Globe className="w-4 h-4 text-[var(--euler-sage)]" />,
        action: '阅读',
        detail: String(url),
        type: 'read'
      };
    }

    // Code/Python tool
    if (toolName.includes('python') || toolName.includes('code') || toolName.includes('execute')) {
      return {
        icon: <Code className="w-4 h-4 text-[var(--euler-copper)]" />,
        action: '运行代码',
        detail: '',
        type: 'code'
      };
    }

    // Reasoning tool
    if (toolName.includes('reason')) {
      return {
        icon: <Lightbulb className="w-4 h-4 text-[#b28a34]" />,
        action: '推理',
        detail: '',
        type: 'reasoning'
      };
    }

    // Default
    return {
      icon: <Wrench className="w-4 h-4 text-[#8a8176]" />,
      action: tool.name,
      detail: '',
      type: 'default'
    };
  };

  const display = getToolDisplay();

  // Parse search results if available - check both tool type and result content
  const getSearchResults = () => {
    if (!tool.result) return null;
    try {
      const results = JSON.parse(tool.result);
      // Handle various result formats from different search APIs
      // Check if result looks like search results (has organic, organic_results, results, or array with link/url)
      if (results.organic && Array.isArray(results.organic)) {
        return results.organic.slice(0, 10);
      }
      if (results.organic_results && Array.isArray(results.organic_results)) {
        return results.organic_results.slice(0, 10);
      }
      if (results.results && Array.isArray(results.results)) {
        return results.results.slice(0, 10);
      }
      // Check if it's an array of items with link/url properties
      if (Array.isArray(results) && results.length > 0 && (results[0].link || results[0].url)) {
        return results.slice(0, 10);
      }
    } catch {
      // Not JSON results
    }
    return null;
  };

  const searchResults = getSearchResults();

  return (
    <div className="space-y-2">
      {/* Action line */}
      <div className="flex items-start gap-2">
        {display.icon}
        <div className="flex-1">
          <span className="text-[var(--euler-graphite)]">{display.action}</span>
          {display.detail && (
            <span className="ml-1 font-medium text-[var(--euler-ink)]">
              {display.type === 'read' ? (
                <a href={display.detail} target="_blank" rel="noopener noreferrer" className="text-[var(--euler-blue)] hover:underline">
                  "{display.detail}"
                </a>
              ) : (
                display.detail
              )}
            </span>
          )}
        </div>
      </div>

      {/* Search results display - pill/chip style */}
      {searchResults && (
        <div className="space-y-3">
          <div className="flex items-center gap-2 text-sm text-[#7d746a]">
            <List className="w-4 h-4" />
            <span>找到 {searchResults.length} 条结果</span>
          </div>
          <div className="flex flex-col gap-2">
            {searchResults.map((result: { title?: string; link?: string; url?: string; favicon?: string; snippet?: string }, idx: number) => {
              const resultUrl = result.link || result.url || '';
              // Extract domain for favicon using Google's favicon service
              let faviconUrl = result.favicon;
              if (!faviconUrl && resultUrl) {
                try {
                  const domain = new URL(resultUrl).hostname;
                  faviconUrl = `https://www.google.com/s2/favicons?domain=${domain}&sz=32`;
                } catch {
                  // Invalid URL, use fallback
                }
              }
              return (
                <a
                  key={idx}
                  href={resultUrl}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="flex max-w-full items-center gap-2 rounded-lg bg-white/65 px-2 py-1 text-sm text-[#6f665d] transition-colors hover:bg-[#eee8dc]"
                  title={result.snippet || result.title}
                >
                  {faviconUrl ? (
                    <img src={faviconUrl} alt={result.title || ''} className="h-4 w-4 flex-shrink-0 rounded-full bg-[#eee8dc] shadow" onError={(e) => {
                      (e.target as HTMLImageElement).style.display = 'none';
                    }} />
                  ) : (
                    <Globe className="h-4 w-4 flex-shrink-0 text-[var(--euler-sage)]" />
                  )}
                  <span className="truncate flex-1">{result.title || resultUrl}</span>
                </a>
              );
            })}
          </div>
        </div>
      )}

      {/* Expandable details for non-search, non-read tools with results */}
      {!searchResults && display.type !== 'read' && tool.result && (
        <div className="ml-6">
          <button
            onClick={() => setIsExpanded(!isExpanded)}
            className="flex items-center gap-1 text-xs text-[#8a8176] hover:text-[var(--euler-ink)]"
          >
            {isExpanded ? <ChevronDown className="w-3 h-3" /> : <ChevronRight className="w-3 h-3" />}
            <span>查看结果</span>
          </button>
          {isExpanded && (
            <pre className="mt-1 max-h-48 overflow-y-auto overflow-x-auto rounded border border-[#ded4c6] bg-white/60 p-2 text-xs text-[#6f665d] whitespace-pre-wrap">
              {tool.result.length > 1000 ? tool.result.slice(0, 1000) + '...' : tool.result}
            </pre>
          )}
        </div>
      )}
    </div>
  );
}

// LogItem for showing real-time logs - filter out internal spans
function LogItem({ log }: { log: Record<string, unknown> }) {
  const logType = (log.type as string) || '';
  const logName = (log.name as string) || '';
  const toolName = (log.tool_name as string) || '';
  const serverName = (log.server_name as string) || '';
  const input = log.input || log.arguments || log.args;

  // Filter out internal spans - these are noisy implementation details
  const internalPatterns = [
    'execute_tool_call',
    'create_message',
    'ToolManager',
    'SGLangClient',
    'MiroThinker',
    'IterativeAgent',
    '.run->',
    'OpenAI',
  ];

  const isInternalSpan = internalPatterns.some(pattern =>
    logName.includes(pattern) || toolName.includes(pattern)
  );

  // Skip internal spans and non-tool logs
  if (isInternalSpan) return null;
  if (logType === 'span_start' || logType === 'span_end') return null;
  if (logType === 'llm_call') return null;

  // Only show actual tool calls
  if (logType !== 'tool_call' && !toolName) return null;

  // Parse to create user-friendly display
  const getDisplay = (): { icon: React.ReactNode; text: string } => {
    const name = toolName.toLowerCase();
    let args: Record<string, unknown> = {};
    if (typeof input === 'object' && input !== null) {
      args = input as Record<string, unknown>;
    } else if (typeof input === 'string') {
      try { args = JSON.parse(input); } catch { /* ignore */ }
    }

    if (name.includes('search') || name.includes('google')) {
      const query = args.query || args.search_query || args.q || '';
      return { icon: <Search className="w-4 h-4 text-[var(--euler-blue)]" />, text: `检索 "${query}"` };
    }
    if (name.includes('scrape') || name.includes('read') || name.includes('fetch')) {
      const url = args.url || args.webpage_url || '';
      return { icon: <Globe className="w-4 h-4 text-[var(--euler-sage)]" />, text: `阅读 ${url}` };
    }
    if (name.includes('python') || name.includes('code')) {
      return { icon: <Code className="w-4 h-4 text-[var(--euler-copper)]" />, text: '运行代码...' };
    }
    if (name.includes('reason')) {
      return { icon: <Lightbulb className="w-4 h-4 text-[#b28a34]" />, text: '推理...' };
    }

    return { icon: <Wrench className="w-4 h-4 text-[#8a8176]" />, text: serverName ? `${serverName} → ${toolName}` : toolName };
  };

  const display = getDisplay();

  return (
    <div className="flex items-center gap-2 text-sm text-[#7d746a]">
      {display.icon}
      <span className="truncate">{display.text}</span>
    </div>
  );
}

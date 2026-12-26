import { File, Loader2, Paperclip, Send, X } from 'lucide-react';
import type { RefObject } from 'react';
import type { UploadResponse } from '../../types/task';

interface TaskComposerProps {
  configs: string[];
  configPath: string;
  onConfigChange: (v: string) => void;
  inputValue: string;
  onInputChange: (v: string) => void;
  onSubmit: () => void;
  disabled: boolean;
  uploadedFile: UploadResponse | null;
  onFileSelect: (e: React.ChangeEvent<HTMLInputElement>) => void;
  onRemoveFile: () => void;
  isUploading: boolean;
  createPending: boolean;
  fileInputRef: RefObject<HTMLInputElement>;
}

const configLabels: Record<string, string> = {
  'config/agent_deep_research.yaml': '文献调研',
  'config/eulerbench/agent_baseline_none.yaml': '逻辑推演',
  'config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml': '模拟计算',
  'config/agent_review_harness.yaml': '多智能体研究（含审查）',
  'config/agent_no_review.yaml': '多智能体研究（无审查）',
  'config/agent_baseline_search.yaml': '文献检索',
  'config/agent_deep_research_plan.yaml': '文献调研与规划',
  'config/agent_multi_deep_research.yaml': '多智能体文献调研',
  'config/agent_multi_deep_research_compute.yaml': '多智能体调研与计算',
  'config/eulerbench/agent_baseline_code.yaml': '代码计算',
  'config/eulerbench/agent_baseline_search_code.yaml': '检索与计算',
  'config/eulerbench/agent_baseline_search_code_harbor.yaml': '检索与计算（Harbor）',
};

/** Bottom composer: config selector, file attach, prompt textarea, send. */
export default function TaskComposer(props: TaskComposerProps) {
  const { disabled } = props;
  return (
    <div className="border-t border-[#ded4c6] bg-[#fbf7ef]/90 p-4 backdrop-blur">
      <form
        onSubmit={(e) => {
          e.preventDefault();
          props.onSubmit();
        }}
        className="mx-auto max-w-3xl"
      >
        <div className="mb-2 flex items-center gap-2">
          <span className="flex-shrink-0 text-xs text-[#8a8176]">研究配置</span>
          <select
            aria-label="研究配置"
            value={props.configPath}
            onChange={(e) => props.onConfigChange(e.target.value)}
            disabled={disabled}
            className={`min-w-0 flex-1 rounded border px-2 py-1 text-xs focus:outline-none ${
              disabled
                ? 'cursor-not-allowed border-[#e3dbd0] bg-[#eee8dc] text-[#aaa196]'
                : 'border-[#d8d0c4] bg-white/65 text-[#6f665d] hover:border-[var(--euler-sage)]'
            }`}
          >
            {props.configs.map((cfg) => (
              <option key={cfg} value={cfg}>
                {configLabels[cfg] ?? cfg.replace('config/', '').replace('.yaml', '')}
              </option>
            ))}
          </select>
        </div>

        {props.uploadedFile && (
          <div className="mb-2 flex items-center gap-2 rounded-lg border border-[#d8d0c4] bg-white/55 p-2">
            <File className="h-4 w-4 text-[var(--euler-sage)]" />
            <span className="flex-1 truncate text-sm text-[var(--euler-graphite)]">{props.uploadedFile.file_name}</span>
            <span className="text-xs text-[#8a8176]">({props.uploadedFile.file_type})</span>
            <button type="button" onClick={props.onRemoveFile} className="rounded p-1 transition-colors hover:bg-[#eee8dc]" title="移除文件">
              <X className="h-4 w-4 text-[#7d746a]" />
            </button>
          </div>
        )}

        <div className="relative flex items-end gap-2">
          <input
            ref={props.fileInputRef}
            type="file"
            className="hidden"
            onChange={props.onFileSelect}
            accept=".xlsx,.xls,.csv,.tsv,.zip,.pdf,.doc,.docx,.txt,.md,.json,.png,.jpg,.jpeg,.mp3,.wav,.mp4"
          />
          <button
            type="button"
            onClick={() => props.fileInputRef.current?.click()}
            disabled={disabled || props.isUploading}
            className={`flex-shrink-0 rounded-xl border p-3 transition-colors ${
              disabled || props.isUploading
                ? 'cursor-not-allowed border-[#e3dbd0] bg-[#eee8dc] text-[#aaa196]'
                : 'border-[#d8d0c4] bg-white/75 text-[#7d746a] hover:border-[var(--euler-sage)] hover:bg-white hover:text-[var(--euler-ink)]'
            }`}
            title="附加文件"
          >
            {props.isUploading ? <Loader2 className="w-5 h-5 animate-spin" /> : <Paperclip className="w-5 h-5" />}
          </button>
          <div className="relative flex-1">
            <textarea
              value={props.inputValue}
              onChange={(e) => props.onInputChange(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' && !e.shiftKey) {
                  e.preventDefault();
                  props.onSubmit();
                }
              }}
              placeholder={disabled ? '请等待当前研究任务完成...' : '向欧拉描述你的研究问题、论文线索或计算目标...'}
              disabled={disabled}
              rows={1}
              className={`w-full resize-none rounded-xl border px-4 py-3 pr-12 shadow-[0_10px_30px_rgba(39,35,31,0.08)] placeholder:text-[#a59b90] focus:outline-none ${
                disabled
                  ? 'cursor-not-allowed border-[#e3dbd0] bg-[#eee8dc] text-[#8a8176]'
                  : 'border-[#d8d0c4] bg-white/85 text-[var(--euler-ink)] focus:border-[var(--euler-copper)] focus:ring-2 focus:ring-[rgba(198,106,66,0.16)]'
              }`}
              style={{ minHeight: '52px', maxHeight: '200px' }}
            />
            <button
              type="submit"
              disabled={!props.inputValue.trim() || props.createPending || disabled || props.isUploading}
              className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg bg-[var(--euler-ink)] p-2 text-white transition-colors hover:bg-[var(--euler-copper)] disabled:cursor-not-allowed disabled:opacity-50"
            >
              {props.createPending ? <Loader2 className="w-4 h-4 animate-spin" /> : <Send className="w-4 h-4" />}
            </button>
          </div>
        </div>
        <p className="mt-2 text-center text-xs text-[#8a8176]">欧拉会给出推理与证据链，关键结论仍需研究者复核。</p>
      </form>
    </div>
  );
}

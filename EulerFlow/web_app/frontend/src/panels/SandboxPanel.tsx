import { Boxes } from 'lucide-react';
import type { PanelContext } from './types';

/**
 * Reserved stub for a future compute-sandbox panel. The data contract: sandbox
 * artifacts (files, plots, generated assets). Tool I/O already lives in the
 * trajectory; this panel will surface the sandbox's produced files separately.
 */
export default function SandboxPanel(_ctx: PanelContext) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-3 p-6 text-center">
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-[#eee8dc]">
        <Boxes className="h-6 w-6 text-[#b8afa5]" />
      </div>
      <div className="text-sm font-medium text-[var(--euler-graphite)]">计算沙箱</div>
      <p className="max-w-xs text-xs leading-relaxed text-[#8a8176]">
        即将上线：展示沙箱产物（生成的文件、图表、数据集）。工具调用的输入/输出已在研究轨迹中可见。
      </p>
      <span className="rounded-full bg-[#eef2f4] px-2 py-0.5 text-[10px] text-[var(--euler-blue)]">Reserved</span>
    </div>
  );
}

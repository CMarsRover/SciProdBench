# Run 输出布局重构 + 沙盒产物采集 + 路 B 轨迹格式

> 状态：**已实现（分支 `feat/run-output-layout`）**。P1 路 B 落盘 / P2 消费方收口 / P3 RunLayout+single_task opt-in / P4 WorkspaceBackend+FS auto+字节护栏+file_manifest 均已落地并单测覆盖（112 passed）。
> 落地说明：① 路 B 现为 **默认**（`EULER_RUN_LAYOUT` 默认开、`TRACE_EVENT_SOURCED` 默认开），设 `0` 可回退旧 flat 布局；与旧 `logs/` 经 `load_task_log` 共存（D4）。本项目内所有 `agent_states`/`worker_runs` 磁盘读均经 `load_task_log`/`project_events` 由事件流派生，故默认翻转不破坏项目内消费方（**跨仓的评分管线若直读 `logs/.../task_*.json` 仍需 D4 前置确认**）；② batch/benchmark **透明吃** 路 B（读路已收口），默认仍写 flat monolith，未强制写路 B（D5：无沙盒）；③ E2B 后端为未跑过的接口实现，Docker 为真实路径，其 cleanup 行为零改动（`DockerBackend` 包住 `cleanup_task_sandboxes`，仅加 manifest，且 §3.2 无沙盒不写 manifest）；④ `traces/sandbox_exec.jsonl`（§6.2 常态化、有界）与 `workspace/console/console.md`（§3.1 人类可读投影、**实时 append**）已接线：docker MCP server 每次 exec 后经 `EULER_SANDBOX_EXEC_JSONL`/`EULER_CONSOLE_MD` env 落盘；⑤ 仅剩沙盒 bind 挂载装配（§5.2）未改 `code_sandbox_docker` 容器创建（bind 仅原生 Linux 适用、非当前测试路径），FS auto 判定已就绪供启用。
>
> 落地后本文移入 `architecture/` 或并入 [trace_format.md](../architecture/trace_format.md)。
>
> 关联文档：[trace_format.md](../architecture/trace_format.md)（事件流格式，本设计的前置）、
> [webapp.md](../architecture/webapp.md)（事件流消费端）、
> [compute_sandbox_docker.md](../architecture/compute_sandbox_docker.md)（Docker 沙盒，被本设计改造采集/落盘路径）。

---

## 0. 一页速览

把当前散落的运行产物收敛成一棵**统一的 `runs/` 目录树**，并解决沿途暴露的三类问题。四件事，一张全景：

```
全局唯一格式改动：路 B —— 轨迹从「单个 {key}.json 整文件重写」改为「append-only jsonl」
   │   承重墙：所有消费方收口到 load_task_log()（webapp 已天然如此）
   │
   ├─ single_task ：采用 RunLayout（task-major 树）+ 沙盒子树 + 路 B
   ├─ eval_batch  ：保留 category-major，只透明吃路 B 的 .jsonl（traces/ 名字本就对得上）
   └─ benchmark   ：保留 flat，只透明吃路 B 的 .jsonl

沙盒采集（仅 single_task / compute 出现）：
   ├─ WorkspaceBackend 三实现：NoSandbox(空) / E2B / Docker(bind|copy)
   ├─ FS backend 平台自适应：原生 Linux→bind，Docker Desktop(Win/Mac)→copy
   ├─ 流输出字节护栏：内核累积上限 + exec 日志单条上限 + 总量滚动上限
   └─ file_manifest：initial/final 快照 → created/modified diff
```

**核心认知（贯穿全文）**：
- "目录重构（问题 2）能否自然解决大输出（问题 1）" → **只解一半**。文件类大输出（artifact）被 bind-mount 在**原生 Linux**上消除；流类大输出（内核 stdout 累积、exec 日志膨胀）与目录正交，**必须独立加字节护栏**。
- 拆文件**不是按 agent 拆**。所有 agent 永远在同一条事件流里，靠字段区分。拆文件是按**写入模式**（只追加 vs 要改写）和**信任边界**（谁能改）两个正交维度拆。

---

## 1. 背景与现状

### 1.1 当前三种运行模式，产物布局各不相同

| 模式 | 入口 | 顶层分组 | 轨迹落点 | 用沙盒 |
|---|---|---|---|---|
| 单任务 | `scripts/run_single_task.py` | **task-major**：`<out>/single_task_<id>_<ts>/`（一目录一任务） | `task_<id>_attempt_N_retry_M.json` 平铺 | ✅ compute docker |
| 批量评测 | `scripts/run_eval_batch.py` | **category-major**：`batch_<ts>/<model>/{reports,console,traces,plans}/` | `traces/<key>.json` | ❌ 纯研究单 agent |
| benchmark | `miroflow/benchmark/run_benchmark.py` | **flat**：`logs/{task_*.json, plan_<id>.json}` | 平铺 | ❌ |

注意：**eval_batch 已经在用 `reports/console/traces/plans/` 分层**，是本设计目录拆分的现成先例，`traces/` 名字直接对得上。

### 1.2 事件流重构已落地（路 B 的前置）

`miroflow/logging/task_tracer.py` 中事件溯源已实现：
- `events: List[Event]` 是**权威 append-only 事件流**（`agent_run` / `message` / `plan`），单一真相源。
- `agent_states` / `worker_runs` 已是**派生投影**，由 `project_events()` 从 events 重放。
- `TRACE_EVENT_SOURCED` 开关：默认 OFF（双写 events + 旧投影），ON 则只存 events。
- 但**磁盘写法仍是整文件重写**：每次 `flush` 把整个 `TaskLogFile`（含上万条 events）`model_dump_json` 后原子替换 → 长任务 O(n²) IO。

路 B 要做的，就是把这步磁盘写法改成真正的 append-only，**事件模型不动**。

### 1.3 沙盒采集现状的三条路径（问题 1 的真实面貌）

`code_sandbox_docker.py` + `sandbox_cleanup.py` 当前有三条独立采集路径，只有一条有界：

| 路径 | 内容 | 截断 | 大输出风险 |
|---|---|---|---|
| A. 给 LLM 的工具返回串 | `CommandResult(...)` | ✅ `MAX_RESULT_LEN=20_000` | 低 |
| B. Debug ops 旁路 `<ops_dir>/<sid>.jsonl` | `raw_outputs`（含完整 base64 `image/png`） | ❌ 无界，仅 `SANDBOX_DEBUG=1` 开 | 高 |
| C. Artifact `docker cp /home/user/task_*` | 整目录 | ❌ 无界，120s timeout | 中高 |

**纠正一个常见误解**：当前**没有任何"生成文件/修改文件"的 manifest**。cleanup 只是 `ls | grep task_` 后整目录 `docker cp`，不区分新建/修改、不记清单。`file_manifest` 是本设计**新增**的东西。

---

## 2. 决策记录（已锁定）

| # | 决策 | 取舍理由 |
|---|---|---|
| D1 | 轨迹走**路 B**（真 append-only jsonl） | 根治整文件重写 O(n²)；匹配 webapp SSE 增量读 |
| D2 | FS backend = `auto\|bind\|copy`，默认 `auto` **平台自适应** | bind 零拷贝红利只在原生 Linux 成立；Docker Desktop(Win/Mac) 上 bind = 逐 op 跨 VM RPC + uid 漂移，反不如 copy |
| D3 | 去掉 `{domain}` 层，可复用旧 log 名 | 简化；domain 不是稳定的一级维度 |
| D4 | runs/ 与旧 `logs/` **共存 + adapter**，非一刀切 | 评分管线（师姐 researchrubrics_harness）可能读 `logs/.../task_*.json`，不可贸然改 |
| D5 | eval_batch **保留 category-major**，只吃格式变化 | 它无沙盒、跑得好；强行 task-major 仅为同构不值当 |
| D6 | 兼容靠**所有消费方收口 `load_task_log()`**，非让模式同构 | 一个归一化读入口挡住所有格式漂移；webapp 已天然如此 |
| D7 | 沙盒挂载**只挂 workspace 子集**，traces/logs 不进沙盒 | 挂载边界 = 信任边界，物理强制"agent 不能改 traces" |
| D8 | 流输出**独立加字节护栏**，不依赖目录重构 | 问题 1 的流类部分与目录正交；exec 日志常态化后更需护栏 |

**待你最终确认的两个子项**（不阻塞主体，可实现期再定）：
- step_logs 拆独立 `steps.jsonl`（推荐，简单）还是并入事件流（更纯但要设计新 event kind）。本文档按**拆独立**写。
- D4 的前置：需向师姐确认评分管线是否读 `logs/.../task_*.json`。若读 → 共存 adapter 是硬约束；若不读 → 可考虑加速迁移。

---

## 3. runs/ 目录结构

### 3.1 树形（去掉 domain 层）

```
runs/
  <task_id>/
    <run_id>/                         # 一次运行（attempt/retry 或时间戳）
      metadata.json                   # runner 写：task_id/run_id/config/model/status/timing

      workspace/                      # agent 可见状态，沙盒可挂部分子树
        input/                        #   宿主预置：prompt.md / data/ / refs/   （沙盒 ro 挂载）
        scratch/                      #   沙盒内中间产物                        （沙盒 rw 挂载）
        plan/plan.json                #   宿主写（plan-manager） = 旧 PLAN_FILE_PATH
        report/
          final_report.md             #   宿主写（SummaryGenerator）
          figures/  tables/           #   引用指向 artifacts/，不另存物理副本
        artifacts/                    #   沙盒自产文件落点（= 旧 /home/user/task_*）（沙盒 rw 挂载）
        console/console.md            #   派生：sandbox_exec 的人类可读投影

      traces/                         # runtime 权威源，agent 不可改（不进沙盒）
        trajectory.jsonl              #   events，逐行 append（所有 agent 在此）
        steps.jsonl                   #   step_logs，逐行 append
        meta.json                     #   task_meta + current_span，小文件重写
        sandbox_exec.jsonl            #   沙盒执行记录（常态化，有界）       【沙盒时才有】
        file_manifest_initial.json    #   工作区初始快照                      【沙盒时才有】
        file_manifest_final.json      #   工作区终态快照                      【沙盒时才有】

      logs/                           # 系统级日志
        orchestrator.log              #   调度级日志
        errors.log                    #   异常/traceback
```

### 3.2 通用核心 vs 沙盒专属（优雅降级）

`runs/` 是**所有运行的统一契约**；沙盒相关子树是**按需出现的可选层**，无沙盒就自然缺席。

| 路径 | 纯研究(无沙盒) | E2B 沙盒 | Docker 沙盒 | 产生方 |
|---|:---:|:---:|:---:|---|
| `metadata.json` | ✅ | ✅ | ✅ | runner |
| `workspace/plan/plan.json` | ✅ | ✅ | ✅ | plan-manager（宿主） |
| `workspace/report/final_report.md` | ✅ | ✅ | ✅ | SummaryGenerator（宿主） |
| `traces/trajectory.jsonl` | ✅ | ✅ | ✅ | tracer |
| `traces/steps.jsonl` `meta.json` | ✅ | ✅ | ✅ | tracer |
| `logs/orchestrator.log` `errors.log` | ✅ | ✅ | ✅ | 系统 |
| `workspace/input/` `scratch/` `artifacts/` | ➖ | ✅ | ✅ | 沙盒 |
| `workspace/console/console.md` | ➖ | ✅ | ✅ | 派生（沙盒 exec 投影，按需建目录） |
| `traces/sandbox_exec.jsonl` | ➖ | ✅ | ✅ | 沙盒 MCP |
| `traces/file_manifest_{initial,final}.json` | ➖ | ✅* | ✅ | cleanup |

\* E2B 的 manifest 走 E2B list/download API（第三条 FS 路径，见 §5）。

下游消费方对沙盒子树一律"存在即读、不存在即跳过"。

---

## 4. 路 B：轨迹的 append-only 落盘

### 4.1 拆文件的唯一逻辑：按写入模式，不是按 agent

> **会无限增长的 → 只能 append；会变但很小的 → 原地重写。两者不能塞一个文件。**

所有 agent（main + 每次 worker 调用）永远在**同一条** `trajectory.jsonl`，靠 `agent` / `run_index` / `span_id` / `parent_span_id` 区分（含并行同名 worker）。拆文件拆的是写法：

| 内容 | 落点 | 写法 | 为什么 |
|---|---|---|---|
| `events`（含所有 agent，**delta 编码**） | `traces/trajectory.jsonl` | 逐行 append，O(1) | 只增不改，最大块 |
| `step_logs`（span 边 + 诊断日志） | `traces/steps.jsonl` | 逐行 append | 只增不改 |
| `task_meta` + `current_span`（会变） | `traces/meta.json` | 整写（小，无所谓） | status running→completed、end_time 收尾才填 |
| `agent_states` / `worker_runs` | **不落盘** | — | 是 events 的派生视图，存了就是同份对话存两遍 + 双真相源 |

矛盾点说清：`task_meta` 要改 status，`events` 要只追加。塞一个文件 → 每改一次 status 就得重写含上万条 events 的整文件（正是现状 O(n²) 病根）。拆开即解。

> **耦合点（实现必读）**：events 的 `parent_span_id` 在**写入时**就从 step_logs 的 `span_start` 烤进事件（内存 `_span_parent` 解析），不是读时拼的。所以 `trajectory.jsonl` 单独读出的事件**自带调用树边**，两个 jsonl 可独立读。重组时不需要交叉引用 steps。

落地 = 打开 event-sourced 模式（停写投影）+ 把单文件落盘改成三文件落盘。

### 4.2 承重墙：`load_task_log()` 升格式无关

所有消费方经由唯一归一化读入口，路 B 改写盘则下游零改：

```
load_task_log(path_or_dir):
  ├─ 旧单文件 {key}.json（含 events 数组）        → 原样
  ├─ 旧更旧 {key}.json（仅 agent_states）         → 原样（已有 ensure_legacy_shape）
  └─ 新 runs/ 的 traces/ 目录                      → 拼装
        trajectory.jsonl + steps.jsonl + meta.json
        → {task_meta, current_span, events, step_logs, agent_states*, worker_runs*}
           (* 读时 project_events 派生)
```

**唯一契约**：新布局读出的 `events` 列表，必须与内存 tracer 里的**逐字节一致**——这保证 webapp "历史 ≡ 实时"不变量（§7.3）。

### 4.3 消费方收口审计结果（已查清）

`load_task_log` 升级要**同时收口"发现层"**：改成接受 **run 目录**（内部解析新 `traces/trajectory.jsonl` 或旧 `task_*.json`），不只接受文件 —— 否则即便读路收口，4 处硬编码 `task_*.json` glob 仍找不到新布局。

| 消费方 | 读路径 | 发现层 | 路 B 修法 |
|---|---|---|---|
| `scripts/trajectory_viewer.py` | ✅ `load_task_log` | ⚠️ glob `task_*.json` + plan.json 直读 | 升级后传 run 目录；plan 路径随 RunLayout 重定向 |
| `scripts/convert_to_qa_trajectory.py` | ✅ `load_task_log` | ⚠️ rglob `task_*.json` | 同上，传 run 目录 |
| `scripts/export_result_md.py` | ❌ **直接 `json.load` 读 step_logs** | glob `task_*.json` | **承重墙漏洞**：step_logs 移去 steps.jsonl → 收口到 `load_task_log` |
| `miroflow/benchmark/eval_utils.py` | ❌ **读-改-写 task_meta**（`update_log_with_evaluation`） | — | **writer，load_task_log 盖不住**：单配 `update_meta(run_dir, patch)` 指向 `meta.json`（read-modify-write 小文件，反而比现在重写 monolith 便宜） |

**两类洞**：(1) 纯读绕过（`export_result_md`）→ 收口 `load_task_log`；(2) 读改写（`eval_utils`）→ 因 `load_task_log` 只读，需独立 `update_meta` helper。`web_app/api/routes/tasks.py` 已天然走 `load_task_log`（§7.3），不在洞列。

---

## 5. WorkspaceBackend：沙盒产物采集的统一接口

把"artifact 落盘 + manifest 快照"抽成接口，三实现，runner 只认接口 → "非 docker 兼容"不是特判，是接口的空实现。

```
WorkspaceBackend (接口)
  ├─ NoSandbox   : 全部 no-op（纯研究路径，沙盒子树不出现）
  ├─ E2B         : artifact 走 E2B download，manifest 走 E2B list API
  └─ Docker      : 由 SANDBOX_FS_BACKEND 决定 bind / copy
        ├─ snapshot_initial()  → file_manifest_initial.json
        ├─ collect_artifacts() → workspace/artifacts/（bind: 已在宿主，no-op；copy: docker cp）
        ├─ snapshot_final()    → file_manifest_final.json + diff
        └─ teardown()          → docker rm + prune registry
```

### 5.1 FS backend 平台自适应（D2）

```
SANDBOX_FS_BACKEND = auto | bind | copy        # 默认 auto，仅 Docker 后端消费

auto 解析：
  docker info 的 Server OperatingSystem 含 "Docker Desktop"  → copy   # Win + Mac
  否则 platform.system() == "Linux"（原生 dockerd）          → bind
  兜底                                                        → copy
显式 bind|copy 覆盖 auto。
```

为什么 Docker Desktop 选 copy：容器跑在隐藏 Linux VM 里，宿主目录不在 VM 内。bind-mount 一个宿主路径 = 每次文件 IO 走 gRPC-FUSE/virtiofs 跨 VM 翻译（逐 op 收税）+ uid 1000 映射漂移；docker cp = 收尾一次 tar 批量搬。生信/数据任务成百上千小文件，copy 完胜。原生 Linux 上 bind 才是真零拷贝（同内核同 inode）。

**团队含义**：你（Win）和 Mac 同事默认 `copy`（行为同现状）；只有 Linux/CI 吃到 bind 零拷贝。**故路径 C 的大小护栏（§6.3）在 Win/Mac 上必须保留**——那里 artifact 仍走 copy。

### 5.2 挂载边界 = 信任边界（D7）

bind 后端只挂 workspace 的**子集**进容器，traces/logs 物理上不进沙盒：

```
宿主 runs/.../workspace/artifacts/  ──mount rw──▶  容器 /home/user/        # /home/user/task_* 即落此
宿主 runs/.../workspace/input/      ──mount ro──▶  容器 /home/user/input/  # 省掉 upload_file 工具
# workspace/plan、report、console 宿主写，不挂；traces/、logs/ 不挂（agent 看不见即不能改）
```

worker prompt 的 `/home/user/task_<id>/` 约定不变 → **prompt 零改动**，延续"切后端不改 prompt"。copy 后端则维持现状 docker cp，cleanup 第 2 步保留。

---

## 6. 流输出字节护栏（问题 1 的幸存部分，D8）

与目录正交，三注入点：

### 6.1 路径 A —— 内核累积上限
`_execute_in_kernel`：维护 `byte_budget`（默认 256KB），`stdout_parts`/`stderr_parts` append 前判预算，超则停止 append + 标 `truncated`，后续帧只丢弃不缓冲。`websockets.connect(max_size=None)` 给单帧上限（如 8MB），超则 drop + warning。**在累积入口截断，不等全量进内存。**

### 6.2 路径 B —— exec 日志有界 + 图像去重
`sandbox_exec.jsonl` 常态化（不再 `SANDBOX_DEBUG` 门控），但写入前：单条 record `outputs` 设字节上限；`display_data` 的 base64 `image/png` 超阈值**只存文件名引用，不存 base64**（replay 本就会去 artifacts/ 找文件再嵌入，存 base64 双重冗余）。per-run 总量滚动上限（如 50MB），超则截尾 + 标记。

### 6.3 路径 C —— 大文件大小护栏（copy 后端 / Win-Mac 必备）
copy 前对每个 task 目录 `du -sb`，超阈值（如 200MB）跳过拷贝 + 在 `file_manifest_final` 标 `skipped_too_large`，不静默拷。bind 后端文件已在宿主，此护栏 no-op。

---

## 7. 兼容性

### 7.1 三种运行模式

```
全局唯一改动：路 B 轨迹格式 + load_task_log 升格式无关 + 消费方收口
   ├─ single_task：采用 RunLayout（task-major）+ 沙盒子树 + 路 B
   ├─ eval_batch ：保留 category-major，只透明吃路 B 的 .jsonl（traces/<id>.json → .jsonl）
   └─ benchmark  ：保留 flat，只透明吃路 B 的 .jsonl
```

兼容不靠模式同构，靠：**(1) 沙盒子树只长在 single_task（batch/benchmark 无沙盒）；(2) 路 B 格式漂移全被 `load_task_log` 一个入口挡住。**

### 7.2 RunLayout 解析器（路径收口）

抽唯一路径解析器，三模式问它要子路径，不各自硬编码：

```
RunLayout(root, task_id, run_id).{
  trajectory_jsonl / steps_jsonl / meta_json        # traces/
  plan_json                                          # workspace/plan/   (= 旧 PLAN_FILE_PATH)
  report_md                                          # workspace/report/
  console_log                                         # workspace/console/ (= batch 的 console/<id>.log)
  artifacts_dir                                       # workspace/artifacts/
  sandbox_exec_jsonl / file_manifest_*               # traces/（沙盒时）
}
```
single_task 用 task-major emitter；batch 用 category-major emitter（只让 traces 文件名吃 `.jsonl`），其余布局不动（D5）。

### 7.3 webapp 影响（已验证：bounded）

webapp 本就吃 `events`，其**两个读事件点已收口 `load_task_log`**（`tasks.py` 的 `_load_disk_events`、`/logs`）。路 B 影响面：

| 组件 | 路 B 后 | 原因 |
|---|---|---|
| `build_trajectory` 整 builder | ✅ 免疫 | 吃 events 列表，不关心来源文件 |
| 整个前端 + 导出 | ✅ 免疫 | 消费 HTTP Trajectory 树，与磁盘解耦 |
| live/内存 `get_task_events` | ✅ 免疫 | 路 B 只改磁盘写法，内存模型不动 |
| `load_task_log()` | ⚠️ 升级 | 认 traces/ 新布局（同时修好 `_load_disk_events` 和 `/logs`） |
| glob `task_*.json` | ⚠️ 改 | 事件移到 traces/，老 glob 找不到 |
| `/plan` `/billing` 路径 | ⚠️ 重定向 | 随 RunLayout 挪位 |

不变量"历史 ≡ 实时"由 `web_app/tests/test_trajectory.py` round-trip 守。`sandbox` 面板是 **reserved 占位（数据契约：沙箱产物）**——本设计的 `sandbox_exec.jsonl` + `artifacts/` + `file_manifest` 正好喂它，加注册表一条 + 组件即点亮。

### 7.4 旧 logs/ 迁移（D4）

新 `runs/` 与旧 `logs/` **共存**：旧布局仍默认，新树 opt-in，`load_task_log` 两种都读，消费方一个一个迁。benchmark 入口最后迁、甚至先不迁。**前置：确认师姐评分管线是否读 `logs/.../task_*.json`。**

---

## 8. file_manifest

`traces/file_manifest_{initial,final}.json`，全新：

- **initial**：沙盒建后、worker 首次执行前快照 `workspace/`：`{path: {size, mtime, sha256?}}`。bind→宿主 `os.walk`；copy→`docker exec find -printf`；E2B→list API。
- **final**：cleanup 时再快照。
- **diff**：`created` / `modified` / `unchanged`——这才是"生成/修改文件"，现状没有。
- sha256 可选；大文件按 size+mtime 判变更，超阈值标 `hash_skipped`。
- 兼用作 §6.3 路径 C 护栏的 `too_large` 标记位。

---

## 9. 实现清单 / 影响文件

| 文件 | 改动 |
|---|---|
| `miroflow/logging/task_tracer.py` | 路 B 落盘：三文件 append/rewrite；`load_task_log` 升格式无关**且改吃 run 目录**（收口发现层）；新增 `update_meta(run_dir, patch)` writer helper；默认走 event-sourced |
| `miroflow/logging/run_layout.py`（新） | `RunLayout` 路径解析器（task-major + category-major emitter） |
| `miroflow/workspace/backend.py`（新） | `WorkspaceBackend` 接口 + NoSandbox/E2B/Docker 三实现 |
| `miroflow/workspace/fs_backend.py`（新） | `SANDBOX_FS_BACKEND` auto 判定（docker info / platform） |
| `miroflow/tool/mcp_servers/code_sandbox_docker.py` | §6.1 内核累积护栏；§6.2 sandbox_exec 常态化 + 有界；bind mount 装配 |
| `miroflow/utils/sandbox_cleanup.py` | 拆出 Docker(bind\|copy) 实现；copy 路径 §6.3 大小护栏；file_manifest 快照/diff |
| `scripts/run_single_task.py` | 改用 RunLayout；接 WorkspaceBackend；产物落 runs/ 树 |
| `scripts/run_eval_batch.py` | traces/<id> 落 `.jsonl`，其余布局不动 |
| `miroflow/benchmark/run_benchmark.py` | 轨迹落 `.jsonl`（透明吃格式） |
| `web_app/api/routes/tasks.py` | `load_task_log` 适配；glob 加 traces/；`/plan` `/billing` 重定向 |
| `web_app/core/task_executor.py` | 磁盘事件读经 `load_task_log`（若未） |
| `scripts/export_result_md.py` | **洞 1 修复**：直读 `json.load` 收口到 `load_task_log`（§4.3） |
| `miroflow/benchmark/eval_utils.py` | **洞 2 修复**：`update_log_with_evaluation` 改用 `update_meta` 写 `meta.json`（§4.3） |
| `scripts/trajectory_viewer.py` `convert_to_qa_trajectory.py` | 发现层传 run 目录给升级后的 `load_task_log`；viewer 的 plan 路径重定向 |
| `docs/architecture/trace_format.md` | 同步路 B 的磁盘格式 |

E2B 后端文件维持"零改动"原则，仅 download 目标路径指向 `workspace/artifacts/`。

---

## 10. 风险与开放项

| 项 | 说明 | 对策 |
|---|---|---|
| step_logs / events 拆开后 span 树重组 | parent_span_id 写时已烤入，读时不需交叉引用 | 实现按"事件自带边"，单测覆盖并行 worker |
| bind 后端 Windows/Mac uid + 性能 | 故默认不在 Desktop 用 bind | D2 auto 已规避；保留显式 `bind` 供实测 |
| 师姐评分管线读 logs/ 路径 | 共存 adapter 是否硬约束取决于此 | 落地前确认（D4 前置） |
| 消费方未全收口 load_task_log | **已审计（§4.3）**：2 洞——`export_result_md` 直读 step_logs、`eval_utils` 读改写 task_meta；另 4 处发现层硬编码 `task_*.json` glob | `load_task_log` 改吃 run 目录（收口发现层）；`export_result_md` 收口；`eval_utils` 配 `update_meta` writer helper |
| 双格式并存期 | runs/ 与 logs/ 同时存在 | load_task_log 同时认；迁移完成后再删旧路径 |

---

## 11. 验证计划

1. **路 B 单元**：合成 events 写三文件 → `load_task_log` 重组 → 与内存 events 逐字节比对（不变量 §4.2）。
2. **webapp round-trip**：`pytest web_app/tests/test_trajectory.py`，磁盘路径"历史 ≡ 实时"不破。
3. **FS backend auto**：mock `docker info` 三种输出（Desktop/原生 Linux/不可达）→ 断言解析 copy/bind/copy。
4. **字节护栏**：注入超大 stdout / 大 base64 图 → 断言截断、jsonl 不爆、返回串仍 ≤20K。
5. **file_manifest diff**：沙盒内 new/modify/touch 文件 → 断言 created/modified/unchanged 三类正确。
6. **三模式回归**：single_task（compute docker）、eval_batch、benchmark 各跑一题，产物落对应布局、消费方（viewer/export/eval）读得通。
7. **沙盒 e2e**：复用 [compute_sandbox_docker.md §8](../architecture/compute_sandbox_docker.md) 三阶段题，bind 与 copy 各跑一遍对照。

---

## 12. 运行参数参照（环境变量一览）

落地引入的所有运行期开关集中于此，方便运行时查阅。**全部 opt-in，未设时行为与重构前一致（D4 共存）。**

| 环境变量 | 取值 / 默认 | 作用 | 消费点 |
|---|---|---|---|
| `EULER_RUN_LAYOUT` | **默认开**（设 `0`/`false`/`no`/`off` 关） | single_task 用 Path B / RunLayout（`runs/<task_id>/<run_id>/` 树）。设 `0` → 旧 flat 布局。**对无沙盒纯研究任务一样生效**（改布局+轨迹格式），但沙盒子树 `workspace/{input,scratch,artifacts}` 与 `file_manifest_*` 按 §3.2 优雅降级——无沙盒则不出现 | `scripts/run_single_task.py` |
| `EULER_TRACES_DIR` | 路径，默认空 | 把当前进程的轨迹写入指定 `traces/` 目录（tracer `bind_run_dir`）。single_task 自动设为 `layout.traces_dir`；手动设可让 batch/benchmark 也产 Path B | `task_runner._attempt_log_target` |
| `SANDBOX_FS_BACKEND` | `auto`(默认)\|`bind`\|`copy` | Docker 沙盒产物采集方式。`auto`：Docker Desktop→`copy`、原生 Linux→`bind`、兜底→`copy`（D2 §5.1） | `workspace/fs_backend.resolve_fs_backend` |
| `SANDBOX_STREAM_MAX_BYTES` | 正整数字节，默认 `262144`(256KB) | 单次 kernel exec 的 stdout/stderr 累积上限（§6.1 ByteBudget），超出在累积入口截断 | `code_sandbox_docker._execute_in_kernel` |
| `TRACE_EVENT_SOURCED` | **默认开**（设 `0`/`false`/`no`/`off` 关） | 只写事件流、跳过 legacy `agent_states`/`worker_runs` 投影（去冗）；读时由 `project_events` 派生。设 `0` 恢复双写安全网。**Path B 落盘恒为 event-sourced，本开关只对旧 flat 布局有额外意义** | `task_tracer.event_sourced_mode` |
| `SANDBOX_DEBUG` | `1`/`true`/`yes`，默认关 | 记录每次 sandbox op 到 `<registry>/ops/<sid>.jsonl`（写入经 §6.2 `bound_outputs` 有界 + image/png 去重）；cleanup 时构建 replay `.ipynb` 并 keep-alive 容器 | `code_sandbox_docker._record_op` |
| `SANDBOX_KEEP_ALIVE` | `1`/`true`/`yes`，默认关 | 仅保留容器供人工排查（不建 replay） | `scripts/run_single_task.py` |
| `SANDBOX_REGISTRY_DIR` | 路径，默认 `./logs/sandboxes` | 沙盒 registry / ops 根目录 | 沙盒 MCP + cleanup |
| `EULER_SANDBOX_EXEC_JSONL` | **自动设置**（single_task RunLayout → `traces/sandbox_exec.jsonl`） | docker MCP server 每次 exec 后追加一条有界记录（§6.2 常态化）。手动不设；MCP 子进程继承此 env 落盘 | `code_sandbox_docker._record_op` |
| `EULER_CONSOLE_MD` | **自动设置**（single_task RunLayout → `workspace/console/console.md`） | 同一条 exec 的人类可读投影，**实时 append**（`tail -f` 可见，§3.1） | `code_sandbox_docker._record_op` |

**护栏内置常量**（无 env，改码调整）：`bound_outputs` 单 record 上限 256KB、base64 `image/png` 内联阈值 64KB（超则转引用）；`manifest` sha256 跳过阈值 8MiB（大文件按 size+mtime 判变更）。

### 12.1 运行 / 验证命令速查

```powershell
# 真实 LLM 单题 —— Path B 树现为默认，无需设任何开关（PowerShell）
python scripts/run_single_task.py --config <config.yaml> --task-question "..."
#   → <output_dir>/<task_id>/<ts>/{traces/{trajectory,steps}.jsonl + meta.json (+ file_manifest_* 仅沙盒时),workspace/{plan,report,console}(+artifacts 仅沙盒时),logs/}
python scripts/trajectory_viewer.py          # 查看（已认 traces/ 新布局）
python scripts/export_result_md.py --latest <output_dir>   # 提取报告（已收口 load_task_log）

# 需要回退到旧 flat 布局（逐文件 monolith）时：
$env:EULER_RUN_LAYOUT = "0"
```

```bash
# 确定性验证（不依赖 LLM / 真 Docker），覆盖 §11 验证项 1-5 + 端到端
.venv/Scripts/python -m pytest \
  tests/logging/test_path_b_layout.py \      # §11.1 路 B byte-identical round-trip
  tests/logging/test_run_layout.py \         # RunLayout / BatchTraceLayout 路径
  tests/workspace/test_workspace_backends.py \   # §11.3 FS auto / §11.4 护栏 / §11.5 manifest / 三 backend
  tests/benchmark/test_attempt_log_target.py \   # flat vs Path B 落点决策
  tests/integration/test_run_layout_e2e.py \     # 一题端到端：run_single_retry→三文件→manifest→load_task_log
  web_app/tests/test_trajectory.py           # §11.2 webapp "历史≡实时"
```
</content>
</invoke>

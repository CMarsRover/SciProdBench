# EulerFlow Framework Design Guide

## Overview

EulerFlow is a multi-agent framework built for scientific research tasks. Its core architecture combines **multi-agent collaboration with three-layer artifact review**, designed for Harbor-format research benchmarks (given input data and task requirements, produce code, result files, and a research report evaluated by a hidden test suite).

Core design principle: **"Stateful framework, relatively stateless agents."** Workflow orchestration, budget enforcement, deliverable verification, and retries are owned and executed by the framework; agents focus solely on reasoning and execution within each individual invocation.

| Topic | Section / Document |
| --- | --- |
| Installing dependencies and running evaluations | Sections 1 and 2 |
| Tracing from CLI launch commands to the Python main loop | [Startup Call Chain](#startup-call-chain) |
| Modifying role permissions, dispatch contracts, and review logic | [Role Allocation](#role-allocation) · [State Ownership](#state-ownership) · [Phase State Machine](#phase-state-machine) · [Typed Dispatch](#typed-dispatch) · [Review Loop](#review-loop) |
| How the framework organizes and schedules agents | Section 3; full specification in [`docs/architecture/phased_harness.md`](docs/architecture/phased_harness.md) |
| Turn control, tool concurrency, and context caching | [Turns and Tool Execution](#turns-and-tool-execution) · [Context and Caching](#context-and-caching) |
| Configuration options and environment switches | Section 4 |
| Known limitations | Section 5 |
| Running the web app, checkpoint recovery, and troubleshooting | Section 6 |
| Running custom queries via CLI | Section 7 |
| Evaluation modes, per-role tool lists, and post-launch checks | [`eval/README.md`](eval/README.md) |

---

## 1. Installation

EulerFlow manages dependencies with `uv` (`uv.lock` is auto-generated and requires no manual maintenance):

```bash
cd EulerFlow
uv sync          # Install dependencies into .venv according to uv.lock
```

### Configuring API Keys

Run `cp -n .env.template .env` inside `EulerFlow` and edit your local `.env`. If the file already exists, fill in any missing fields based on the [template](.env.template).

| Purpose | `.env` Field | When to Configure |
| --- | --- | --- |
| Primary model | `EULERFLOW_MODEL` | Defaults to `deepseek-v4-pro-0813` in Harbor; override per run with `--model` |
| OpenAI-compatible API | `OPENAI_BASE_URL`, `OPENAI_API_KEY` | Shared by all roles; the endpoint must support `tools` and `tool_calls` in Chat Completions |
| Search & web scraping | `SERPER_API_KEY`, `JINA_API_KEY` | Required when using search or web-scraping tools |
| Webpage summarization | `SUMMARY_LLM_BASE_URL`, `SUMMARY_LLM_API_KEY`, `SUMMARY_LLM_MODEL_NAME` | Required when scraping webpages and generating summaries |

Single-task evaluation, batch evaluation, review replay, and the web app all share the [environment loader script](../../../harborformat/scripts/_llm_env.sh) and [launch_env.py](eval/launch_env.py), with no dependency on root-level repository credential files. Base URLs and API keys are read as pairs, and exported environment variables take precedence over `.env`. Within the same source, the optional `EULERFLOW_OPENAI_BASE_URL` / `EULERFLOW_OPENAI_API_KEY` pair takes precedence over the generic `OPENAI_*` pair for evaluation and web runs. When default full review is enabled, the same service must support both the primary model and the reviewer model.

---

## 2. Running Evaluations

### Choosing an Agent Configuration

The first argument to [eval/run_eval.sh](eval/run_eval.sh) selects the agent organization mode for Harbor tasks. The table below also lists standalone research configurations loaded via `--config` in [run_single_task.py](scripts/run_single_task.py):

| Mode | Harbor Evaluation Config | General Research Config |
| --- | --- | --- |
| `single` (single-agent) | [Search & Code Execution](config/eulerbench/agent_baseline_search_code_harbor.yaml): one agent handles search, computation, and report writing | [Basic Search](config/agent_baseline_search.yaml) · [Deep Research](config/agent_deep_research.yaml) · [Planned Deep Research](config/agent_deep_research_plan.yaml) |
| `multi` (multi-agent) | [Research & Compute](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml): coordinator decomposes and dispatches search/compute subtasks and synthesizes the report | [Multi-Agent Search](config/agent_multi_deep_research.yaml) · [Multi-Agent Search & Compute](config/agent_multi_deep_research_compute.yaml) |

`multi` enables full review by default; use `--review` to configure which roles participate in verification (see [Role Allocation](#role-allocation)). `ablation` runs a batch controlled comparison across the same task list with three arms: multi-agent full review, multi-agent without review, and single-agent baseline.

```bash
cd env/EulerMind/EulerFlow

# Single-agent: run a single task in the foreground
eval/run_eval.sh single --task ../../../harborformat/chemistry/q_909fa571

# Multi-agent: preview the task list, then launch in the background
eval/run_eval.sh multi --tasks reviewtask --dry-run
eval/run_eval.sh multi --tasks reviewtask --name my_run

# Multi-agent: specify Claude as the primary model
eval/run_eval.sh multi --tasks reviewtask \
    --model claude-opus-4-8 --name claude48_openai

# Preview batch ablation experiment
eval/run_eval.sh ablation --dry-run

# Check status, tail logs, or stop a run
eval/run_eval.sh multi --name my_run --status
eval/run_eval.sh multi --name my_run --follow
eval/run_eval.sh multi --name my_run --stop
```

Single-task runs write to `logs/eval/single/<config_name>/` by default; batch runs write to `logs/eval/<name>/`. Always assign a distinct `--name` to each batch.

| Log / Artifact File | Description |
| --- | --- |
| `journal.md` | Appends one summary line per completed task (passed tests, elapsed time, cost) |
| `scoreboard.txt` / `.csv` | Aggregated evaluation scoreboard |
| `<arm>/<task>__a<n>/<trial>/agent/eulerflow.stdout` | Full per-task stdout log; run `grep '^\[EF '` to extract the event stream |
| `launches.log` | Full launch arguments recorded for each run |

### Model Selection

The primary model is resolved in order of precedence: `--model` > exported `MODEL` > `EULERFLOW_MODEL` > default. The adapter applies the [model mapping table](../../../harborformat/agents/eulerflow_search_code.py#L128) and [_euler_llm_overrides](../../../harborformat/agents/eulerflow_search_code.py#L380) to override either the single agent or the coordinator and both workers.

| `--model` | Config File | Protocol |
| --- | --- | --- |
| `deepseek-v4-pro` | `config/llm/base_deepseek.yaml` | OpenAI-compatible |
| `claude-opus-4-8` | `config/llm/base_claude48.yaml` | OpenAI-compatible |

The reviewer model is pinned via `pin_base` in [build_llm_client](miroflow/llm/factory.py#L31) and does not change with `--model`. It defaults to `config/llm/base_claude48.yaml`. If your endpoint does not serve that model, set `EULERFLOW_REVIEWER_LLM` in `.env` to point to another available config.

All roles use OpenAI function calling uniformly: requests declare tools via `tools`, models invoke them via `tool_calls`, and the framework returns outputs with `role: tool` and matching `tool_call_id`. XML tags inside response text do not trigger tool execution.

---

## 3. Core Architecture and Execution Mechanics

### Startup Call Chain

The table below traces the default `eval/run_eval.sh multi` execution path. `harborformat/` resides at the workspace root (three levels above this README); if only the `EulerMind` sub-repository is checked out, inspect these external scripts in the full workspace.

| Stage | Code Entry Point | Responsibility |
| --- | --- | --- |
| 1. Config selection | [eval/run_eval.sh](eval/run_eval.sh#L77) | Selects the config based on `single` / `multi` and review policy; the default MDR batch arm is `full` |
| 2a. Single-task launch | [single-task branch](eval/run_eval.sh#L106) → [run_phased_review.sh](../../../harborformat/scripts/run_phased_review.sh#L48) | Exports `EULERFLOW_HARBOR_CONFIG`, loads `.env`, validates required model credentials, and runs `harbor run` in the foreground |
| 2b. Batch launch | [task-list branch](eval/run_eval.sh#L125) → [run_review_ablation.sh](../../../harborformat/scripts/run_review_ablation.sh#L154) → [_review_ablation_worker.sh](../../../harborformat/scripts/_review_ablation_worker.sh#L16) | Loads `.env` before spawning tmux; `arm_config` picks per-arm configs (`full` uses [the YAML inheriting the reference config](config/eulerbench/ablation/multi_deep_research_compute_phased_review_full.yaml)), and `--parallel` sets trial concurrency |
| 3. Harbor adapter | [EulerFlowSearchCodeAgent.run](../../../harborformat/agents/eulerflow_search_code.py#L257) | Resolves the existing task container, injects `HARBOR_SANDBOX_CONTAINER`, passes the prompt, config, and model overrides to the host EulerFlow subprocess, and writes stdout to `agent/eulerflow.stdout` |
| 4. Config load & main agent init | [main in run_single_task.py](scripts/run_single_task.py#L416) → [load_config](config/__init__.py#L17) → [test_single_task](scripts/run_single_task.py#L47) → [build_agent_from_config](miroflow/agents/factory.py#L26) | Merges config and CLI overrides via Hydra; initializes the run directory and `PLAN_FILE_PATH`, then instantiates the coordinator according to `entrypoint: main_agent` and `type` |
| 5. Main loop | [run_single_task](miroflow/benchmark/task_runner.py#L396) → [run_single_retry](miroflow/benchmark/task_runner.py#L290) → [BaseAgent.run](miroflow/agents/base.py#L133) → [run_internal](miroflow/agents/iterative_agent_with_rollback.py#L101) | Executes each turn sequentially: LLM call, tool call validation, regular tool and subtask execution, result handling, and phase transition commit |
| 6. Delivery & export | [write_report](miroflow/tool/mcp_servers/code_sandbox_harbor.py#L574) → [adapter teardown](../../../harborformat/agents/eulerflow_search_code.py#L339) | For standard research tasks, the coordinator writes `/app/report.md`; after subprocess exit, the adapter checks/recovers the report as needed, embeds charts, exports artifacts, and records usage |

> **Tip**: Always inspect `agent/task_question.txt` first when verifying review criteria. While preserving Harbor's original `instruction.md`, the adapter strips environment and grading wrapper sections via [_euler_task_question](../../../harborformat/agents/eulerflow_search_code.py#L146). Throughout this document, "original task prompt" refers to this filtered text passed to EulerFlow.

The web app uses a separate entry point: [run_review_web.sh](web_app/run_review_web.sh) launches the container and web server, [Runtime](web_app/core/runtime.py) spawns an isolated Python execution process, and [TaskExecutor](web_app/core/task_executor.py) calls [sandbox_prep](web_app/core/sandbox_prep.py) to prepare task inputs. When [agent_review_harness.yaml](config/agent_review_harness.yaml) is selected, everything from main-agent construction onward reuses the exact same factory and main loop.

### Design Stance

| Principle | Meaning |
| --- | --- |
| Deterministic logic belongs in code | Current phase, remaining budget, deliverable existence, and defect routing are all decided by deterministic code |
| Judgment belongs to the model | Task decomposition, worker selection, coding, quality assessment, and report synthesis are delegated to the LLM |
| Never trust model output formatting | Every model output parsed by code has tolerant parsing, one formatting-repair opportunity, and a raw-text fallback |
| Every retry has an upper bound | Once exhausted, the framework advances, allows pass-through, or reports honestly—never spinning indefinitely |
| Reviewers bypass the reviewed | Review inputs are assembled directly by the framework, and defects are delivered verbatim to workers without passing through the coordinator |

The coordinator persists for the entire task lifecycle. Workers and reviewers are freshly instantiated on every invocation and close their tool sessions upon exit; worker continuation works by injecting the saved conversation history into a fresh instance.

```text
                         ┌──────────────────────── Framework (Stateful) ─────────────────────────┐
                         │ Phase State Machine │ Budget Ledger │ Plan Item States                │
                         │ Session Store │ Ownership Ledger │ Contracts │ Snapshots │ Turn Clock │
                         └───────────────────────────────────────────────────────────────────────┘
                                 ▲ R/W                           ▲ R/W
   Task ──► coordinator ── execute_subtask ──► Dispatch Loop ──► worker (ephemeral instance)
            (plan / synth)                          │                │ write files, run code
                 ▲                                  │◄───────────────┘ report
                 │                                  │ (1) File check ──missing──► resume same worker
                 │                                  │ (2) Freeze compute snapshot, launch reviewer
                 │                                  │       blocking defects ──verbatim──► same worker fixes
                 │                                  │       after fix ──► reviewer re-verifies
                 └──── report + result block + verdict ──┘
                 └──── (3) Issue VERDICT only for undecided items
```

### Role Allocation

All four roles belong to `multi` mode. Use `--review` to adjust verification ownership while keeping planning, dispatch, and computation workflows unchanged.

| Multi-Agent Review Policy | (1) File Check | (2) Independent Reviewer | (3) Coordinator Review |
| --- | --- | --- | --- |
| `--review full` (default) | On | Reviews compute deliverables | Reviews undecided items and orchestrates revisions |
| [`--review coordinator`](config/eulerbench/ablation/multi_deep_research_compute_phased_review_coordinator.yaml) | On | Off | Handles all content review and revision scheduling |
| [`--review none`](config/eulerbench/ablation/multi_deep_research_compute_phased_review_none.yaml) | Off | Off | Skips review and revision; proceeds directly to report synthesis |

| Dimension | coordinator | agent-worker | compute-worker | reviewer |
| --- | --- | --- | --- | --- |
| Core responsibility | Task decomposition, dispatch, and final report synthesis | Literature search and reading; produces cited findings | Writes code, runs computations, and produces files in the sandbox | Independently audits a single deliverable against the original task prompt |
| Role config | [main_agent](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L84) | [agent-worker](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L240) | [compute-worker](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L291) | [reviewer](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L359) |
| Role prompt | [Coordination & Synthesis](config/prompts/prompt_outer_deep_research_compute_harbor_phased.yaml) | [Search & Citation](config/prompts/prompt_worker_deep_research.yaml) | [Compute & Delivery](config/prompts/prompt_compute_worker_harbor.yaml) | [Review & Verification](config/prompts/prompt_reviewer.yaml) |
| Tools & boundaries | Plan management, subtask dispatch, sandbox connection, artifact inspection, `write_report` | Search, scraping, [container file reading](miroflow/tool/mcp_servers/reading_mcp_harbor.py#L115), sub-item management; no code execution or file-writing tools | Search, sub-item management, code execution, file read/write; no `write_report` | Artifact inspection, code execution/re-runs; no dedicated file-writing tool; prompt restricts writes to snapshot `scratch/` |
| Lifecycle | Single instance for the entire task | New instance per call | New instance per call | New instance per review |
| Turn limit | 40 | 50 | 50 | 40 |

All four roles share `IterativeAgentWithToolAndRollback`. When modifying permissions, check each role's `tools` and `tool_blacklist` first, then inspect tool filtering in [ToolManager.get_all_tool_definitions](miroflow/tool/manager.py#L325). The coordinator is additionally constrained by [phase rules](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L173). Note that only the two workers are registered under [main_agent.sub_agents](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L120); the reviewer is instantiated dynamically by the framework inside the dispatch loop.

### State Ownership

| Tracked State | Owner & Update Timing | Code Location |
| --- | --- | --- |
| Current phase, regular/revision counts, pending reviews, verdicts, successful calls | The main loop creates a `middleware_session` per run; each middleware stores state per instance, and the phase machine settles accounting in `after_turn` | [BaseMiddleware._state](miroflow/middleware/base.py#L53) · [PhaseMachineMiddleware._init_state](miroflow/middleware/phase_machine.py#L183) |
| Original task prompt, sessions, deliverable ownership | The framework maintains `_task_description`, `_worker_sessions`, `_worker_session_counters`, and `_contracts_by_item` on the coordinator instance to resume conversations by session and query file ownership by plan item | [save task text](miroflow/agents/iterative_agent_with_rollback.py#L107) · [register ownership](miroflow/agents/base.py#L341) · [save session](miroflow/agents/base.py#L489) |
| Plan & progress | `PLAN_FILE_PATH` points to the run's `plan.json`; the coordinator creates top-level items, workers may edit only sub-items, and the phase machine updates top-level status and defect notes | [plan_file_path](miroflow/plan/schema.py#L35) · [plan permission check](miroflow/tool/mcp_servers/plan_manager_mcp_server.py#L27) · [_set_item](miroflow/middleware/phase_machine.py#L209) |
| Sandbox & delivery evidence | `create_sandbox` attaches to the Harbor container and middleware caches `sandbox_id`; the container persists `/app/coding`, `/app/results`, `/app/logs/exec`, and `/app/logs/review_snapshots` | [attach container](miroflow/tool/mcp_servers/code_sandbox_harbor.py#L407) · [log execution](miroflow/tool/mcp_servers/code_sandbox_harbor.py#L490) · [create snapshot](miroflow/agents/subtask_review.py#L147) |

Three core identifiers have distinct roles: `plan_item_id` identifies a work item, `session_id` identifies a resumable worker conversation, and `sandbox_id` identifies the execution environment. `plan.json` tracks plan progress only and cannot restore worker conversations after a process restart on its own.

### Phase State Machine

```text
PLAN → DISPATCH → Dispatch loop returns
                    ├─ Items still missing verdicts → REVIEW → Aggregate verdicts
                    └─ All verdicts present ──────────────────→ Aggregate verdicts
Aggregate verdicts
  ├─ Defects found & revision budget left → REVISE → Re-enter dispatch loop
  ├─ Pending work & regular budget left ──→ DISPATCH
  └─ Otherwise ───────────────────────────→ SYNTHESIZE → write_report
```

**Independent review happens inside the dispatch loop.** Seeing a reviewer in logs while the coordinator skips the `REVIEW` phase is completely normal. To trace a single coordinator turn, read [PhaseMachineMiddleware](miroflow/middleware/phase_machine.py#L145) in this order:

1. [before_llm_call & after_model](miroflow/middleware/phase_machine.py#L457): Injects phase instructions, parses `VERDICT` entries, and validates tool permissions, plan items, and remaining budget. Out-of-bounds calls are rejected up to 3 times by default, after which a warning is logged and execution proceeds.
2. [after_tool_calls_batch](miroflow/middleware/phase_machine.py#L489) & [after_turn](miroflow/middleware/phase_machine.py#L503): Collects structured outcomes by call ID, excludes pre-dispatch rejections, settles dispatch budgets, updates the plan, and decides whether `REVIEW` is needed.
3. [_finish_review](miroflow/middleware/phase_machine.py#L265) & [_on_no_calls](miroflow/middleware/phase_machine.py#L395): Marks passed items `done`, records unresolved defects in the plan, transitions to `REVISE` when budget allows, or marks failed items `cancelled` when budget is exhausted. `_on_no_calls` handles plain-text replies without tool calls, checking whether required `compute-worker` calls and a successful `write_report` occurred (with bounded nudges).

### Turns and Tool Execution

A single model response may emit multiple tool calls, counting collectively as one turn. Turn limits apply per agent invocation; when a worker resumes, its history is restored while its turn counter resets. Coordinator dispatches to workers are budgeted separately.

| Role | Default Limit | [Turn Clock](miroflow/middleware/turn_clock.py#L85) Notifications |
| --- | --- | --- |
| coordinator | 40 turns | No turn clock attached; the phase machine reports remaining dispatch budget |
| Both workers | 50 turns per run | Announces total turn budget and call-batching guidance after turn 1; reminds at 25, 10, and 4 turns left |
| reviewer | 40 turns per review | Reminds at 10 and 4 turns left; skips the worker turn-1 announcement |

The turn clock appends reminders to the latest tool result without mutating the system prompt. If a worker or reviewer still requests tools on its final turn, [after_model](miroflow/middleware/turn_clock.py#L104) rejects the call up to twice, instructing it to submit a final report or review verdict. The [main loop](miroflow/agents/iterative_agent_with_rollback.py#L432) records a clean final-turn submission as `completed` and marks `reached_limit` only when turns are exhausted without wrapping up (or when approaching the context limit triggers truncation).

**Same-turn parallel execution**: [ToolManager.execute_tool_calls_batch](miroflow/tool/manager.py#L630) executes standard tool calls in the same batch concurrently by default (up to the first 10 calls per batch, returned in original call order). Workers can search multiple queries or read multiple independent files in one turn; sequential steps (such as writing a script and running it) should be chained into a single command or split across turns. The [turn-1 announcement](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L65) encourages batching independent calls, though the framework does not merge calls automatically. Concurrent worker dispatches from the coordinator follow a separate [parallel dispatch path](miroflow/middleware/parallel_worker.py#L57).

### Typed Dispatch

[BaseAgent.init_tool_definitions](miroflow/agents/base.py#L204) calls [expose_sub_agents_as_tools](miroflow/utils/tool_utils.py#L65) to expose both workers as callable tools for the coordinator, using the tool name to distinguish new tasks from session resumptions:

| Tool | Interface Contract | Framework Handling |
| --- | --- | --- |
| [execute_subtask](miroflow/agents/subtask_contract.py#L83) | Requires `subtask`, `plan_item_id`, and `deliverables` (`[]` for pure search). Dispatch prompts instruct listing `acceptance` criteria item by item, though the schema allows omitting it (defaults to `[]`) | [Injects sandbox_id](miroflow/middleware/sandbox_autofill.py#L97) → [parse](miroflow/agents/subtask_contract.py#L136) validates top-level item, file paths, and compute sandbox → [render_task](miroflow/agents/subtask_contract.py#L185) renders the task prompt. Invalid contracts immediately return `rejected` without launching a worker or consuming budget |
| [continue_subtask](miroflow/utils/tool_utils.py#L50) | Requires `session_id` (from `worker_session_id` in prior reports) and `instruction`. When revising multiple items simultaneously, include `Plan item ID: <id>` in the instruction so the [phase machine can locate the item](miroflow/middleware/phase_machine.py#L320) | [Resumes the session](miroflow/agents/base.py#L295) by reusing the original contract, system prompt, and conversation history, appending unresolved blocking defects, and spinning up a fresh worker instance |

[run_sub_agents_as_mcp_tools](miroflow/agents/base.py#L529) selects serial or [parallel dispatch](miroflow/middleware/parallel_worker.py#L57) (up to 4 concurrent workers per turn in the reference config), and the coordinator awaits the full batch. Every call flows through `_dispatch` inside [_make_sub_agent_dispatch](miroflow/agents/base.py#L268), orchestrating execution, missing-file recovery, review, repair, and session persistence.

### Review Loop

The three review layers divide responsibility as follows: Layers 1 and 2 execute before worker output returns to the coordinator, while Layer 3 handles only items that still lack a framework verdict.

| Layer | Code Entry Point | Conditions & Routing |
| --- | --- | --- |
| (1) File check | [missing_deliverables](miroflow/agents/subtask_contract.py#L242) · [resume & review branch](miroflow/agents/base.py#L389) | Verifies that declared deliverables exist and are non-empty. If a worker finishes normally with missing files, the original session is resumed once by default to supply them. Truncated submissions follow the rule below |
| (2) Independent review | [subtask_review config](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml#L143) · [run_review](miroflow/agents/subtask_review.py#L434) | Covers `compute-worker` only by default. [build_brief](miroflow/agents/subtask_review.py#L367) assembles the original task prompt, work breakdown, contract, snapshot, and worker report so the reviewer audits this item's scope against the original prompt. If snapshotting is unavailable, the reviewer is instructed to inspect live deliverables read-only |
| (3) Coordinator review | [_framework_verdict](miroflow/middleware/phase_machine.py#L296) · [after_model](miroflow/middleware/phase_machine.py#L460) | Worker failure, abort, missing files, or reviewer rejection causes the framework to issue `REVISE` directly; reviewer approval yields `PASS`. Undecided items (e.g., search reports or reviewer errors) go to the coordinator to emit `VERDICT[id]`; existing framework verdicts cannot be overridden |

- **Handling truncated submissions**: The [dispatch loop](miroflow/agents/base.py#L404) checks deliverables first. If status is `reached_limit` with missing files, automatic file-recovery and independent review are skipped and the state machine marks `REVISE`. If the session was preserved, no missing files were found, and both `independent` and `independent_on_turn_limit` are enabled, compute tasks still enter independent review while the framework [warns the reviewer](miroflow/agents/base.py#L430) that the report is a forced wrap-up from truncation. When file checking is unavailable (`missing=None`), review still proceeds and the result block is tagged `NOT verified`.
- **Routing defects back to workers**: [parse_review](miroflow/agents/subtask_review.py#L314) validates that blocking defects include concrete evidence and quotes matching the original task prompt; items failing either check are downgraded to notes. [ReviewOutcome.followup](miroflow/agents/subtask_review.py#L196) compiles the defect list, and the [dispatch loop](miroflow/agents/base.py#L472) sends it verbatim to the original worker session. After repair, file checking, snapshot freezing, and reviewer re-verification run again. Notes and `req_gap` entries are forwarded to the coordinator.
- **Revisions and dispatch budget accounting**: Each dispatch includes up to 1 missing-file resumption and 1 independent-review repair round by default; these consume LLM calls without deducting extra coordinator dispatch budget. [attach_outcome](miroflow/agents/subtask_contract.py#L274) formats the output as `[subtask_result]` for the coordinator and `result["contract"]` for the phase machine. If revision is still required, calls dispatched during `REVISE` draw from 1 reserved revision slot first, then from the remaining balance of the 4 regular dispatch slots.
- **Tracing issues in logs**: In per-task `agent/eulerflow.stdout`, filter by `[EF ` and the session label (e.g., `compute-worker#1`) to trace `dispatch → finished → file check → review → continue`. Automated tests cover the [phase loop](tests/agents/test_phase_machine_loop.py), [contracts and file recovery](tests/agents/test_subtask_contract.py), [blocking defects, repair, and re-review](tests/agents/test_subtask_review.py#L170), and [ablation arm configs](tests/utils/test_review_harness_config.py).

### Context and Caching

The framework persists worker sessions for resumption; before each LLM request, the client builds a separate message copy to control the exact payload sent on that turn:

1. **Batch trimming**: [LLMClientBase._remove_tool_result_from_messages](miroflow/llm/base.py#L246) always preserves the initial task message. Both workers and the reviewer count subsequent `user` / `tool` messages (multiple tool results within a single message count as one). Both the retention floor and batch size default to 15: up to 29 messages are kept intact; at message 30, the oldest 15 are replaced with placeholders; at message 45, the next 15 are replaced. Keeping the trim boundary fixed between batches improves prompt-prefix cache reuse. `assistant` messages are never trimmed, and this trimming is disabled for the coordinator by default.
2. **Call-result pair repair**: Before sending a request, [pair repair](miroflow/llm/tool_protocol.py#L116) inserts placeholder results for any unmatched tool calls before [converting to OpenAI message format](miroflow/llm/tool_protocol.py#L231). Multiple results from the same turn are returned individually by `tool_call_id`.
3. **Cache accounting**: Batch trimming reduces mutations to the historical message prefix; reported cache hits depend on usage fields returned by the OpenAI-compatible endpoint (see [billing tracker](miroflow/billing/tracker.py#L98)).

---

## 4. Configuration

The reference harness is a single self-contained file:

```text
config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml
```

Shared switches sit at the top of the file; per-role turn limits, tool concurrency, review targets, and repair rounds live inside each role block.

| Option | Default | Description | Env Variable |
| --- | --- | --- | --- |
| `tool_protocol` | `openai` | Loads the [unified tool protocol](config/tool_protocol/openai.yaml) for all roles; clients execute structured function calls only | Fixed |
| `worker_turns.clock` | `true` | Enables turn announcements, reminders, and final-turn wrap-up for both workers (turn limits still apply when disabled; reviewer is configured separately) | `EULERFLOW_WORKER_TURN_CLOCK` |
| `worker_turns.remind_at` | `[25, 10, 4]` | Remaining turn counts at which workers receive reminders | — |
| `worker_turns.announce` | See YAML | Text sent to workers after turn 1 explaining total turns, turn semantics, and call batching | — |
| Reviewer `TurnClockMiddleware.remind_at` | `[10, 4]` | Remaining turn thresholds for reviewer reminders | — |
| Per-role `tool_execution.parallel` | `true` | Enables concurrent execution of regular tool calls within a turn (see Section 5 for env-var boolean parsing caveat) | `PARALLEL_TOOL_EXECUTION` |
| `ParallelWorkerMiddleware.max_concurrency` | `4` | Maximum workers running concurrently within a single task | — |
| Worker / reviewer `llm.keep_tool_result` | `15` | Minimum recent messages retained beyond the initial task message during trimming | — |
| `keep_tool_result_batch` | `15` | Number of old messages replaced per trim batch (creates a 15–29 message window with the retention floor; set to `1` for per-message trimming) | `EULERFLOW_TRIM_BATCH` |
| `review_layers.file_check` | `harbor` | Layer 1 file check policy; set to `none` to disable | — |
| `review_layers.file_check_resume` | `1` | Number of resumptions allowed when deliverables are missing | — |
| `review_layers.independent` | `true` | Enables Layer 2 independent review | — |
| `review_layers.independent_on_turn_limit` | `true` | Allows `reached_limit` submissions meeting the [review criteria](#review-loop) to enter independent review | — |
| `main_agent.subtask_review.workers` / `rounds` | `[compute-worker]` / `1` | Workers covered by independent review and maximum repair rounds per dispatch | — |
| `review_layers.coordinator` | `true` | Enables Layer 3 coordinator `REVIEW` phase | — |
| `review_layers.revision` | `true` | Enables the `REVISE` phase after failed reviews | — |

Ablation configs live under `config/eulerbench/ablation/`, inheriting from this reference file and overriding only `review_layers`. The single-agent baseline is `config/eulerbench/agent_baseline_search_code_harbor.yaml`.

For tool-protocol details (available tools per role and prompt injection mechanics), see [`eval/README.md`](eval/README.md) and the tool configuration section in `env/EulerMind/README.md`.

---

## 5. Known Limitations

| Limitation | Details |
| --- | --- |
| Webpage scraping currently unavailable | The summarizer model used by `scrape_and_extract_info` returns `Invalid token`; check `SUMMARY_LLM_*` in `.env`. When scraping fails, `agent-worker` relies solely on search snippets |
| File deliverables can be dispatched to `agent-worker` | `agent-worker` can read container files but has no file-writing tools. Contract validation does not yet reject such dispatches, leaving missing files unrecoverable by that worker |
| `compute-worker` still leans toward turn-by-turn execution | The [compute prompt](config/prompts/prompt_compute_worker_harbor.yaml#L124) frames actions around "the next sandbox call" (allowing concurrent plan updates). While turn announcements encourage batching, grouping remains up to the model |
| Boolean parsing bug for parallel tool env var | `oc.env` in the reference YAML passes `PARALLEL_TOOL_EXECUTION=false` as a non-empty string, which [ToolManager](miroflow/tool/manager.py#L119) evaluates as truthy. To force serial execution, set boolean `tool_execution.parallel: false` directly in the role YAML |
| Native OpenAI-compatible protocol untested end-to-end | Currently covered by unit tests only |
| Interaction between turn clock and missing-file guard | After `compute-worker` is blocked from calling tools on its final turn, a separate guard may still demand missing deliverables. Both checks have retry caps; in the worst case, the run ends as truncated |
| Review scope boundaries depend on model judgment | Omitted requirements within an item's scope can still raise blocking defects; unassigned requirements are recorded only as `req_gap` for the coordinator (see [scope rules](config/prompts/prompt_reviewer.yaml#L49)) |
| Reviewer read-only restriction is not hard-isolated | The [file inspection tool](miroflow/tool/mcp_servers/code_sandbox_harbor.py#L325) excludes `/app/data` from readable paths; moreover, the reviewer can still execute commands, so write boundaries rely on prompt compliance |
| Two stacked retry layers on timeout | Framework 3 retries × SDK 2 retries; when single generations run long, one turn can exceed 45 minutes |
| Execution budget caps turns only | No per-worker wall-clock time cap or token cap is enforced yet |
| Billing attribution undercounts reviewer cost | Reviewer token usage is currently folded into coordinator counts and priced at the coordinator's rate |

See Section 13 of the architecture specification for the complete list.

---

## 6. Running the Web App

The web app shares the same agent main loop as Harbor evaluations and provides the `/app` workspace via a local Docker container. By default, it runs one research task at a time. Run all commands below from the `EulerFlow/` directory.

### First-Time Setup

Requires macOS or Linux with Docker, `uv`, Node.js, and npm installed. Verify dependencies, Docker connectivity, and the local sandbox image:

```bash
uv sync
docker info
docker image inspect miroflow-sandbox:latest --format '{{.Id}}'
```

- Run `bash docker/sandbox/build.sh` only if Docker is reachable and the image is missing. If you encounter `permission denied`, check your user's Docker permissions first.
- Configure your local `.env` as described in [Configuring API Keys](#configuring-api-keys) (see the [template](.env.template)): base URLs and API keys must be set in pairs, following the same precedence rules as Section 1 (exported env vars > `.env`; within the same source, `EULERFLOW_OPENAI_*` > `OPENAI_*`). Add `SERPER_API_KEY` and `JINA_API_KEY` when using literature search and webpage scraping.

### Starting and Reconnecting

```bash
bash web_app/run_review_web.sh
```

The [launch script](web_app/run_review_web.sh) automatically builds the frontend and starts the web server (no separate Vite process required). Open [http://127.0.0.1:8000/](http://127.0.0.1:8000/). If the port is in use, run `MIROFLOW_PORT=8001 bash web_app/run_review_web.sh` and open the URL printed in the terminal.

| Terminal Message | Meaning |
| --- | --- |
| `Sandbox OK` | Verified that the container user can write to coding/results directories and read artifact snapshots |
| `Reconnecting Web to active runner` | The detached execution runner is still active, so container setup and self-checks are skipped; reopen the existing session to continue viewing without resubmitting |

> **Note**: Before upgrading, wait for any legacy in-process tasks to finish. Newer runs execute inside a [detached runner process](web_app/core/runner.py). To restart only the web server, press `Ctrl+C` in its terminal and rerun the launch command (active runs continue with their original config). Stopping Docker, killing the runner process, or rebooting will interrupt execution.

### Submitting a Research Task

1. Click **New Research** and pick a preset under **Research Configuration** from the table below.
2. Enter your research question and attach a single file or ZIP workspace via the paperclip button. In the Harbor sandbox, uploaded inputs land in `/app/data/` (if a ZIP archive has a single top-level folder, that wrapper directory is stripped on extraction). Editable copies belong in `/app/coding/`, outputs in `/app/results/`, and the final report at `/app/report.md`.
3. After submission, inspect calls and results in **Research Trace**, view the coordinator–plan–worker topology in **Task Graph** (click any worker for details), and preview, download, or browse historical file versions in **Compute Sandbox**.

| Config | Purpose |
| --- | --- |
| [agent_review_harness.yaml](config/agent_review_harness.yaml) | Default web config; inherits the reference harness. Use `EULERFLOW_WEB_MODEL` to set the coordinator and worker model, and `EULERFLOW_REVIEWER_LLM` for the reviewer |
| [agent_multi_deep_research_compute_harbor_review.yaml](config/eulerbench/agent_multi_deep_research_compute_harbor_review.yaml) | **Simulation Compute** shortcut; uses the reference config's per-role model settings directly |
| [agent_no_review.yaml](config/agent_no_review.yaml) | Disables the review loop for baseline/control runs |

> **Note**: Starting a new task wipes `/app` inside the shared container—ensure any needed artifacts are archived or downloaded first. Only use `bash web_app/run_review_web.sh --reset` (clears workspace and starts the server) or `bash web_app/run_review_web.sh --stop` (removes the container) when the sandbox is idle; neither flag should be used for routine web-server restarts.

### Checkpoints and Retries

- **Automatic checkpoints & resume**: After each coordinator tool turn, the [checkpoint module](web_app/core/checkpoint.py) persists the conversation, phase state, plan, worker sessions, and sandbox outputs. After a pause or failure, click **Resume from Checkpoint** when available to restore the latest complete checkpoint; **Rerun** starts from scratch.
- **Resume requirements & side effects**: Resuming requires the original uploaded files, a compatible config, and the same container image. Incomplete turns may re-invoke tools and LLM calls, causing duplicate operations and additional cost.
- **Worker request retries & timeout**: Worker LLM requests encountering connection errors, timeouts, or HTTP `408` / `500` / `502` / `503` / `504` automatically receive up to 2 additional retries (2s and 4s backoff). Authentication and billing errors are not retried. The default web LLM call timeout is 300s and can be adjusted via `LLM_CALL_TIMEOUT`.

### Run Artifacts and Troubleshooting

| Path | Contents |
| --- | --- |
| `web_app/sessions/<id>.json` | Session state and current run directory `log_path` |
| `web_app/sessions/.runtime/<id>/` | Detached runner log `runner.log` and latest complete checkpoint `checkpoint.zip` |
| `logs/web_runs/<run>/` | Per-run trace, plan, report, retry log `retries.jsonl`, and artifact archive `sandbox.zip` (generated as execution progresses) |

Sandbox snapshots refresh roughly every 15 seconds during execution and are archived upon completion. Archiving covers regular non-hidden files under `/app/coding/`, `/app/results/`, and `/app/report.md`, capped at 500 files and 64 MiB total; if a snapshot is incomplete, the previous complete checkpoint is retained. Deleting a session in the UI does not delete on-disk logs, checkpoints, or archives.

**Common Web Issues**

- **UI shows disconnected**: Check the [web health endpoint](http://127.0.0.1:8000/api/health) (substitute your custom port if changed). If the server exited, restart it following [Starting and Reconnecting](#starting-and-reconnecting).
- **Coordinator turn count stops advancing**: Inspect worker tool activity, latest event timestamps, and `runner.log` (the coordinator turn counter remains static while awaiting parallel workers). If HTTP `402` appears, check quota and billing status on your model account.
- **Sandbox shows zero artifacts**: Run `docker exec eulerflow-web-sandbox ls -lh /app/coding /app/results` to verify actual files inside the container (replace the container name with `WEB_SANDBOX_NAME` if customized). If the UI shows a historical snapshot, confirm the latest run is selected.

**Developer Debugging (SSE Event Stream)**

Research Trace, Task Graph, Compute Sandbox, and metrics all subscribe to `GET /api/tasks/{id}/events?since=N`: SSE `event` replays events with sequence numbers greater than `N`, `update` triggers view refreshes, and `status` / `done` signal state transitions and run completion. When a run resumes as a new execution, the event cursor resets to `0`.

---

## 7. Running Custom Queries via CLI

Outside of Harbor evaluations and the web app, EulerFlow can run custom research queries directly from the CLI (requires `OPENAI_*`, `SERPER_*`, etc. in `.env`):

```bash
# Single query
.venv/bin/python scripts/run_single_task.py \
  --config config/agent_deep_research.yaml \
  --task-question "Your research question"

# Batch queries: place prompts in data/my_queries.jsonl
LLM_REQUEST_TIMEOUT=120 LLM_CALL_TIMEOUT=180 LLM_MAX_RETRIES=2 \
.venv/bin/python scripts/run_eval_batch.py \
  --queries data/my_queries.jsonl \
  --model config/llm/base_custom.yaml \
  --max-concurrent 1
```

Outputs are written to `logs/single_task_tests/` by default, or to the directory specified by `--output-dir`.

---

## 8. Troubleshooting

| Symptom | Cause | Resolution |
| --- | --- | --- |
| Hangs at `Starting MCP server 'plan-manager-mcp-server' ...` with no output (behind proxy) | `magika` (a dependency of `markitdown`) initializes over the network via HTTP proxy on import and stalls on proxy handshake errors | Lazy loading is implemented in `miroflow/tool/mcp_servers/utils/smart_request.py` and `miroflow/utils/file_content_utils.py`. If it still occurs, run `unset http_proxy https_proxy HTTP_PROXY HTTPS_PROXY` or `export NO_PROXY=127.0.0.1,localhost` |
| `Unknown option: --tasksenv/EulerMind/...` | Long command line wrapped during copy-paste and dropped a space | `cd env/EulerMind/EulerFlow` first and use the short task-list name `--tasks reviewtask` |
| Code changes do not affect running trials | Active trial processes do not hot-reload code | Stop with `--stop` and relaunch using a new `--name` |
| Abnormally long trial time; `journal.md` shows `no log written for N min` | Machine slept or lost network connectivity | Keep the host awake; add affected trials to `<output_dir>/excluded_cells.tsv` and rerun |
| `starting independent reviewer` missing from logs | Worker was truncated with missing deliverables, or `review_layers.independent` is `false` | Check the `finished: status=` and `file check` lines in the same log |

For web-app issues, see [Run Artifacts and Troubleshooting](#run-artifacts-and-troubleshooting) in Section 6; for more evaluation troubleshooting notes, see the known-issues section of [`eval/README.md`](eval/README.md).

---

## 9. Documentation and Maintenance

| Document | Summary |
| --- | --- |
| [`docs/architecture/phased_harness.md`](docs/architecture/phased_harness.md) | Complete reference-harness specification: state management, four framework responsibilities, state machine, contracts, error handling, and file index |
| [`eval/README.md`](eval/README.md) | Evaluation modes, per-role tool inventories, launch workflows, and verification checklists |
| `env/EulerMind/README.md` | Tool-calling protocol details |
| `docs/architecture/harness_overview.md`, `harness.md` | Layered architecture overview; middleware and plan implementation details |

**Maintenance convention**: Whenever core framework behavior or the reference config changes, update Section 3 (execution mechanics), Section 4 (defaults), Section 5 (known limitations), and the architecture specification in sync, logging the revision date in the specification's changelog.

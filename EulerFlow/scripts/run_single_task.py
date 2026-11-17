#!/usr/bin/env python3
"""
Run a single task with the configured agent.

Usage:
    python run_single_task.py --config config/standard_gaia-validation-text-103_kimi_k25.yaml --task-id <task_id>
    python run_single_task.py --config config/standard_gaia-validation-text-103_kimi_k25.yaml --task-question "What is 2+2?"
    python run_single_task.py --config config/standard_gaia-validation-text-103_kimi_k25.yaml --task-index 0
"""

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path
from datetime import datetime, timezone, timedelta

# Use EulerFlow's local miroflow over the editable install
sys.path.insert(0, str(Path(__file__).parent.parent))

CST = timezone(timedelta(hours=8))

import dotenv
from omegaconf import DictConfig

from config import load_config
from miroflow.benchmark.eval_utils import Task, Evaluator
from miroflow.benchmark.task_runner import run_single_task as _run_single_task
from miroflow.agents import build_agent_from_config
from miroflow.llm.preflight import check_llm_endpoint
from miroflow.logging.task_tracer import get_tracer


def parse_task_from_json(x: str) -> Task:
    """Parse a task from a JSON string."""
    data = json.loads(x)
    return Task(
        task_id=data["task_id"],
        task_question=data["task_question"],
        ground_truth=data["ground_truth"],
        file_path=data.get("file_path"),
        metadata=data.get("metadata", {}),
    )


def test_single_task(cfg: DictConfig, task: Task):
    """Test a single task with the configured agent."""

    print("=" * 80)
    print("Testing Single Task")
    print("=" * 80)
    print(f"Task ID: {task.task_id}")
    print(f"Question: {task.task_question}")
    if task.file_path:
        print(f"File Path: {task.file_path}")
    if task.ground_truth:
        print(f"Ground Truth: {task.ground_truth}")
    print("=" * 80)

    # Set up output directory.
    #
    # Two layouts coexist (D4):
    #  - Path B / RunLayout (latest, DEFAULT): the task-major
    #    runs/<task_id>/<run_id>/ tree with traces/ + workspace/ subtrees.
    #  - flat (legacy, opt-in via EULER_RUN_LAYOUT=0): the old
    #    <output_dir>/single_task_<id>_<ts>/{task_*.json, plan.json, report_*.md}.
    timestamp = datetime.now(CST).strftime("%Y%m%d_%H%M%S")
    _rl = os.environ.get("EULER_RUN_LAYOUT")
    _use_run_layout = _rl is None or _rl.strip() == "" or _rl.strip().lower() not in {
        "0", "false", "no", "off"
    }
    layout = None
    tracer = get_tracer()

    if _use_run_layout:
        from miroflow.logging.run_layout import RunLayout

        # §3.2 graceful degradation: only the core dirs are pre-created. The
        # sandbox subtree (workspace/{input,scratch,artifacts}) appears on demand
        # when a sandbox actually runs (Docker cleanup mkdirs artifacts/ during
        # copy); a pure-research run leaves it absent. The Docker backend below
        # likewise skips file_manifests when no sandbox was used.
        layout = RunLayout.create(cfg.output_dir, task.task_id, timestamp).ensure(
            sandbox=False
        )
        output_dir = layout.run_dir
        os.environ["PLAN_FILE_PATH"] = str(layout.plan_json)
        # run_single_retry binds this traces dir before tracer.start().
        os.environ["EULER_TRACES_DIR"] = str(layout.traces_dir)
        # The docker sandbox MCP server (subprocess, inherits this env) writes
        # each exec to sandbox_exec.jsonl + live console.md (real-time, §3.1/§6.2).
        os.environ["EULER_SANDBOX_EXEC_JSONL"] = str(layout.sandbox_exec_jsonl)
        os.environ["EULER_CONSOLE_MD"] = str(layout.console_log)
        # Infra fallback archives & Agent downloads land inside the run tree (§3.2.1).
        os.environ["SANDBOX_ARCHIVE_DIR"] = str(layout.run_dir / "sandbox_archives")
        os.environ["SANDBOX_TMPFILES_DIR"] = str(layout.run_dir / "tmpfiles")
        tracer.set_log_path(str(layout.run_dir))
    else:
        output_dir = Path(cfg.output_dir) / f"single_task_{task.task_id}_{timestamp}"
        output_dir.mkdir(parents=True, exist_ok=True)
        os.environ["PLAN_FILE_PATH"] = str(output_dir / "plan.json")
        os.environ["SANDBOX_ARCHIVE_DIR"] = str(output_dir / "sandbox_archives")
        os.environ["SANDBOX_TMPFILES_DIR"] = str(output_dir / "tmpfiles")
        for _k in ("EULER_TRACES_DIR", "EULER_SANDBOX_EXEC_JSONL", "EULER_CONSOLE_MD"):
            os.environ.pop(_k, None)
        tracer.set_log_path(str(output_dir))

    # Only create evaluator when ground truth is provided
    evaluator = None
    if task.ground_truth:
        evaluator = Evaluator(
            cfg=cfg.benchmark,
            parse_func=parse_task_from_json,
        )

    # Instantiate agent
    print("\nInitializing agent...")
    agent = build_agent_from_config(cfg=cfg)
    print(f"Agent initialized: {agent.__class__.__name__}")
    llm_client = getattr(agent, "llm_client", None)
    if llm_client:
        print(
            f"Model: {llm_client.model_name}  "
            f"(provider: {llm_client.__class__.__name__})"
        )
        try:
            endpoint = check_llm_endpoint(llm_client)
        except RuntimeError as exc:
            try:
                asyncio.run(agent.aclose())
            except Exception:
                pass
            raise SystemExit(str(exc)) from exc
        if endpoint is not None:
            print(
                "LLM endpoint reachable: "
                f"{endpoint.host}:{endpoint.port} ({endpoint.base_url})"
            )

    # Run the single task
    print("\nRunning task...")
    execution_cfg = cfg.benchmark.execution

    plan_file = layout.plan_json if layout is not None else Path(output_dir) / "plan.json"
    report_path: Path | None = None
    result = None

    # --- Sandbox pre-flight (Docker backend only) ---
    # 1. Sweep orphan registry entries whose containers are already dead.
    # 2. Snapshot the surviving IDs so the finally-block cleanup only destroys
    #    sandboxes created *during this run*, leaving concurrent runs' sandboxes
    #    untouched (fixes R8).
    registry_dir = os.environ.get("SANDBOX_REGISTRY_DIR", "./logs/sandboxes")
    _registry_path = Path(registry_dir) / "registry.json"
    pre_run_ids: set[str] = set()
    try:
        from miroflow.utils.sandbox_cleanup import (
            sweep_orphan_registrations,
            _extract_from_registry,
        )
        swept = sweep_orphan_registrations(_registry_path)
        if swept:
            print(f"[Sandbox sweep] removed {len(swept)} orphan(s) from previous runs: {swept}")
        pre_run_ids = set(_extract_from_registry(_registry_path))
    except Exception:
        pass  # Not a Docker run or registry not yet created — ignore silently

    async def _run_and_close():
        # Close the main agent's MCP session pool INSIDE this event loop.
        # anyio binds each stdio_client cancel scope to the loop+task that
        # entered it (the main agent opens its stdio sessions during
        # init_tool_definitions, in this loop). Closing the pool from the
        # separate asyncio.run(agent.aclose()) in the finally below would exit
        # those scopes from a foreign loop → per-server "cancel scope in a
        # different task" RuntimeError + leftover stdio reader tasks cancelled at
        # loop teardown → CancelledError that interrupts main-agent teardown
        # (no report.md, plan top-item stuck in_progress). Sub-agents already
        # self-close in run_as_mcp_tool; only the main agent's pool reaches here.
        # Mirrors the web app, which aclose()s in its own loop (web_app/core/task_executor.py).
        try:
            return await _run_single_task(
                cfg=cfg,
                agent=agent,
                task=task,
                pass_at_k=1,
                max_retry=execution_cfg.get("max_retry", 1),
                evaluator=evaluator,
                exceed_max_turn_summary=execution_cfg.get("exceed_max_turn_summary", False),
                prompt_manager=agent.prompt_manager
                if hasattr(agent, "prompt_manager")
                else None,
            )
        finally:
            try:
                await agent.aclose()
            except Exception:
                pass

    try:
        result = asyncio.run(_run_and_close())

        # Display results
        print("\n" + "=" * 80)
        print("RESULTS")
        print("=" * 80)

        print(f"Status: {result.status}")
        summary = result.model_response.get("summary", "") if isinstance(result.model_response, dict) else ""
        full_answer = result.model_boxed_answer or summary or "N/A"
        TRUNCATE_LEN = 300
        if len(full_answer) > TRUNCATE_LEN:
            print(f"Final Answer: {full_answer[:TRUNCATE_LEN]}...\n(truncated, see report file)")
        else:
            print(f"Final Answer: {full_answer}")
        if task.ground_truth:
            print(f"Ground Truth: {task.ground_truth}")
            print(f"Correct: {result.judge_result or 'N/A'}")

        if result.error_message:
            print(f"Error: {result.error_message}")

        print(f"\nOutput directory: {output_dir}")

        # Find and display the log file
        if layout is not None:
            print(f"Task log (traces): {layout.traces_dir}")
        else:
            log_files = list(output_dir.glob("task_*.json"))
            if log_files:
                print(f"Task log: {log_files[0]}")

        # Billing summary (only when billing_enabled: true in LLM config)
        llm_client = getattr(agent, "llm_client", None)
        if llm_client and getattr(llm_client, "billing_enabled", False):
            from miroflow.billing.tracker import format_billing_summary
            tool_calls = getattr(agent, "_tool_calls", {})
            summary = format_billing_summary(llm_client, tool_calls)
            if summary:
                print(summary)
                # RunLayout: billing lives under logs/ (webapp /billing resolver
                # checks there); flat: at the run dir root.
                billing_dir = layout.logs_dir if layout is not None else output_dir
                billing_dir.mkdir(parents=True, exist_ok=True)
                billing_path = billing_dir / f"billing_{task.task_id}.txt"
                billing_path.write_text(summary, encoding="utf-8")
                print(f"Billing log: {billing_path}")

        # Save full report to markdown (must run BEFORE sandbox cleanup so the
        # cleanup pipeline can rewrite [artifact:...] references in place).
        llm_client = getattr(agent, "llm_client", None)
        from miroflow.utils.report_utils import save_task_report
        report_path = save_task_report(
            output_dir=layout.report_dir if layout is not None else output_dir,
            task_id=task.task_id,
            status=result.status,
            full_answer=full_answer,
            model_info=llm_client.model_name if llm_client else "unknown",
            ground_truth=task.ground_truth or None,
            judge_result=result.judge_result or None,
            error_message=result.error_message or None,
        )
        print(f"Report: {report_path}")
    finally:
        # Sandbox cleanup runs even if the task crashed: copy artifacts out,
        # rewrite the report, then docker rm. Order matters — artifacts must
        # be extracted before container removal. See miroflow.utils.sandbox_cleanup.
        # pre_run_ids prevents touching sandboxes that belong to concurrent runs.
        #
        # Debug mode (SANDBOX_DEBUG=1): build a replayable .ipynb per sandbox and
        # keep the containers alive for manual inspection. SANDBOX_KEEP_ALIVE=1 is
        # a lighter opt-in that keeps containers without building replays.
        def _truthy(name: str) -> bool:
            return os.environ.get(name, "").lower() in {"1", "true", "yes"}

        debug = _truthy("SANDBOX_DEBUG")
        keep_alive = debug or _truthy("SANDBOX_KEEP_ALIVE")
        try:
            if layout is not None:
                # RunLayout: collect artifacts into workspace/artifacts/, write
                # file_manifests into traces/, then teardown — all via the
                # WorkspaceBackend (Docker impl wraps the proven cleanup pipeline).
                from miroflow.workspace.backend import DockerBackend
                from miroflow.workspace.fs_backend import resolve_fs_backend

                backend = DockerBackend(
                    artifacts_dir=layout.artifacts_dir,
                    traces_dir=layout.traces_dir,
                    plan_file=plan_file,
                    registry_path=_registry_path,
                    pre_run_ids=pre_run_ids if pre_run_ids else None,
                    fs_backend=resolve_fs_backend(),
                )
                backend.snapshot_initial()
                cleanup_summary = backend.finalize(
                    report_path=report_path, keep_alive=keep_alive, debug=debug
                )
            else:
                from miroflow.utils.sandbox_cleanup import cleanup_task_sandboxes

                cleanup_summary = cleanup_task_sandboxes(
                    plan_file=plan_file,
                    output_dir=Path(output_dir),
                    report_path=report_path,
                    registry_path=_registry_path,
                    pre_run_ids=pre_run_ids if pre_run_ids else None,
                    keep_alive=keep_alive,
                    debug=debug,
                )
            if cleanup_summary["sandbox_ids"]:
                print(
                    f"\n[Sandbox cleanup] ids={cleanup_summary['sandbox_ids']} "
                    f"copied={len(cleanup_summary['copied'])} dirs "
                    f"destroyed={cleanup_summary['destroyed']}"
                )
            for path in cleanup_summary.get("replays") or []:
                print(f"[Sandbox replay] {path}")
            kept = cleanup_summary.get("kept_alive") or []
            if kept:
                print(
                    "\n[Sandbox keep-alive] containers left running for inspection "
                    "(remove manually when done):"
                )
                for k in kept:
                    sid = k["sandbox_id"]
                    port = k.get("host_port")
                    print(f"  • {sid}")
                    print(f"      docker exec -it {sid} bash")
                    if port:
                        print(
                            f"      jupyter lab --gateway-url=http://localhost:{port} "
                            "--GatewayClient.auth_token=''   "
                            "(pip install jupyterlab; connects to the live kernel)"
                        )
                print(
                    "  Cleanup all kept sandboxes: "
                    "python -m miroflow.tool.mcp_servers.code_sandbox_docker --cleanup"
                )
        except Exception as exc:  # noqa: BLE001
            print(f"[Sandbox cleanup] failed (non-fatal): {exc}")

        # Idempotent safety net. The main agent's MCP pool is already closed
        # inside _run_and_close() above (in the SAME loop that opened it — see
        # the comment there). MCPSessionPool.close() short-circuits on the
        # second call (`if self._closed: return`), so this never touches a
        # cancel scope from this foreign loop. It only does real work if the
        # pool was somehow left open (e.g. _run_and_close raised before its
        # finally ran).
        try:
            asyncio.run(agent.aclose())
        except Exception as exc:  # noqa: BLE001
            print(f"[Agent close] failed (non-fatal): {exc}")

    print("=" * 80)

    return result


def _docker_preflight(config_path: str) -> None:
    """Verify Docker daemon and sandbox image are available before a Docker run.

    Only runs when *config_path* contains the word 'docker' (cheap heuristic).
    Exits with a clear error message instead of letting the first tool call fail
    deep inside the agent loop (fixes R1).
    """
    if "docker" not in config_path.lower():
        return

    import subprocess as _sp

    # --- Check 1: daemon reachable ---
    try:
        r = _sp.run(
            ["docker", "info", "--format", "{{.ServerVersion}}"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode != 0:
            raise RuntimeError(r.stderr.strip() or "docker info failed")
    except FileNotFoundError:
        print(
            "\n[Docker preflight] ERROR: 'docker' command not found.\n"
            "  Install Docker Desktop (Windows/Mac) or Docker Engine (Linux).\n"
            "  https://docs.docker.com/get-docker/",
            file=sys.stderr,
        )
        sys.exit(1)
    except Exception as exc:
        print(
            f"\n[Docker preflight] ERROR: Docker daemon is not reachable: {exc}\n"
            "  Windows: start Docker Desktop.\n"
            "  Linux:   sudo systemctl start docker",
            file=sys.stderr,
        )
        sys.exit(1)

    # --- Check 2: sandbox image exists ---
    image = os.environ.get("SANDBOX_IMAGE", "miroflow-sandbox:latest")
    try:
        r = _sp.run(
            ["docker", "image", "inspect", image, "--format", "{{.Id}}"],
            capture_output=True, text=True, timeout=10,
        )
        if r.returncode != 0:
            print(
                f"\n[Docker preflight] ERROR: sandbox image '{image}' not found.\n"
                "  Build it first:\n"
                "    ./docker/sandbox/build.sh\n"
                "  or set SANDBOX_IMAGE to an existing image.",
                file=sys.stderr,
            )
            sys.exit(1)
    except Exception as exc:
        print(f"\n[Docker preflight] WARNING: could not verify image '{image}': {exc}")


def main():
    parser = argparse.ArgumentParser(description="Test a single task")
    parser.add_argument(
        "--config-path",
        "--config",
        type=str,
        required=True,
        help="Path to configuration file (e.g., config/standard_gaia-validation-text-103_kimi_k25.yaml)",
    )
    parser.add_argument(
        "--task-id",
        type=str,
        help="Specific task ID to run",
    )
    parser.add_argument(
        "--task-question",
        type=str,
        help="Task question to run (if task-id not provided)",
    )
    parser.add_argument(
        "--task-index",
        type=int,
        help="Index of task in benchmark file (0-based)",
    )
    parser.add_argument(
        "--ground-truth",
        type=str,
        help="Ground truth answer (optional, for custom questions)",
    )
    parser.add_argument(
        "--file-path",
        type=str,
        nargs="+",
        help="Path(s) to attached file(s) for the task",
    )
    parser.add_argument(
        "--output-dir",
        type=str,
        default="logs/single_task_tests",
        help="Output directory for logs",
    )
    parser.add_argument(
        "--override",
        type=str,
        nargs="+",
        metavar="KEY=VALUE",
        help="Hydra config overrides, e.g. --override main_agent.llm._base_=config/llm/base_qwen.yaml",
    )

    args = parser.parse_args()

    # Load environment variables
    dotenv.load_dotenv(dotenv_path=Path(__file__).parent.parent / ".env")

    # Load configuration
    print(f"Loading configuration from: {args.config_path}")
    extra_overrides = args.override or []
    cfg = load_config(args.config_path, f"output_dir={args.output_dir}", *extra_overrides)
    print(f"[DEBUG] main_agent.llm = {dict(cfg.main_agent.llm)}")

    # Fast-fail if Docker daemon or image is missing (R1)
    _docker_preflight(args.config_path)

    # Determine which task to run
    task = None

    if args.task_id or args.task_index is not None:
        # Load task from benchmark file
        evaluator = Evaluator(cfg=cfg.benchmark, parse_func=parse_task_from_json)
        all_tasks = evaluator.load_tasks()

        if args.task_index is not None:
            if 0 <= args.task_index < len(all_tasks):
                task = all_tasks[args.task_index]
                print(f"Selected task at index {args.task_index}")
            else:
                print(
                    f"Error: Task index {args.task_index} out of range (0-{len(all_tasks)-1})"
                )
                sys.exit(1)
        elif args.task_id:
            matching_tasks = [t for t in all_tasks if t.task_id == args.task_id]
            if matching_tasks:
                task = matching_tasks[0]
                print(f"Found task with ID: {args.task_id}")
            else:
                print(f"Error: Task with ID '{args.task_id}' not found")
                print(f"Available task IDs: {[t.task_id for t in all_tasks[:5]]}...")
                sys.exit(1)

    elif args.task_question:
        # Create a custom task
        import uuid

        file_path = args.file_path
        if file_path and len(file_path) == 1:
            file_path = file_path[0]
        task = Task(
            task_id=str(uuid.uuid4()),
            task_question=args.task_question,
            ground_truth=args.ground_truth or "",
            file_path=file_path,
            metadata={},
        )
        print("Created custom task")

    else:
        print("Error: Must provide --task-id, --task-index, or --task-question")
        parser.print_help()
        sys.exit(1)

    # Run the task
    result = test_single_task(cfg, task)

    # Exit with appropriate code
    if result.status == "completed":
        sys.exit(0)
    else:
        sys.exit(1)


if __name__ == "__main__":
    main()

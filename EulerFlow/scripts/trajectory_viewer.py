"""Standalone trajectory viewer for EulerMind single_task test runs.

Usage:
    python scripts/trajectory_viewer.py
    python scripts/trajectory_viewer.py --port 8765
    python scripts/trajectory_viewer.py --logs-dir /custom/logs/path
"""

import argparse
import json
import re
import sys
import webbrowser
from pathlib import Path

import uvicorn
from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.middleware.cors import CORSMiddleware

# Read task logs through the canonical loader so event-sourced (P2) logs get
# their agent_states/worker_runs derived from the event stream.
sys.path.insert(0, str(Path(__file__).parent.parent))
from miroflow.logging.task_tracer import load_task_log  # noqa: E402

# ---------------------------------------------------------------------------
# Resolve logs directory (project_root/logs/single_task_tests)
# ---------------------------------------------------------------------------
PROJECT_ROOT = Path(__file__).parent.parent
DEFAULT_LOGS_DIR = PROJECT_ROOT / "logs" / "single_task_tests"

app = FastAPI(title="EulerMind Trajectory Viewer")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])

LOGS_DIR: Path = DEFAULT_LOGS_DIR


# ---------------------------------------------------------------------------
# Discovery helpers — recognise both legacy (task_*.json) and Path B (traces/)
# ---------------------------------------------------------------------------

def _attempt_targets(run_dir: Path) -> list[Path]:
    """Task-log read targets in a run dir: legacy ``task_*.json`` monoliths, or
    the Path B ``traces/`` dir (which ``load_task_log`` accepts directly)."""
    targets = sorted(
        f for f in run_dir.iterdir() if re.match(r"task_.+\.json$", f.name)
    )
    if targets:
        return targets
    # Path B: identified by traces/meta.json (always written; jsonl may be empty).
    if (run_dir / "traces" / "meta.json").exists():
        return [run_dir / "traces"]
    if (run_dir / "meta.json").exists():
        return [run_dir]
    return []


def _resolve_plan(run_dir: Path) -> Path | None:
    """Plan file location across layouts: legacy ``plan.json`` at run root, or
    Path B / RunLayout ``workspace/plan/plan.json``."""
    for candidate in (run_dir / "plan.json", run_dir / "workspace" / "plan" / "plan.json"):
        if candidate.exists():
            return candidate
    return None


def _build_attempt(target: Path) -> dict:
    """Normalise one task-log target into the viewer's attempt shape."""
    data = load_task_log(target)
    return {
        "filename": target.name,
        "task_meta": data.get("task_meta", {}),
        "step_logs": data.get("step_logs", []),
        "agent_states": {
            k: {
                "summary": v.get("state", {}).get("summary", ""),
                "message_count": len(v.get("state", {}).get("message_history", [])),
            }
            for k, v in data.get("agent_states", {}).items()
        },
        "worker_runs": {
            agent_name: [
                {
                    "run_index": run.get("run_index", i),
                    "started_at": run.get("started_at", ""),
                    "completed_at": run.get("completed_at", ""),
                    "summary": run.get("state", {}).get("summary", ""),
                    "message_history": run.get("state", {}).get("message_history", []),
                }
                for i, run in enumerate(runs)
            ]
            for agent_name, runs in data.get("worker_runs", {}).items()
        },
    }


# ---------------------------------------------------------------------------
# API
# ---------------------------------------------------------------------------

@app.get("/api/runs")
def list_runs():
    """Return all test run folders sorted newest-first."""
    if not LOGS_DIR.exists():
        return JSONResponse({"runs": [], "error": f"Directory not found: {LOGS_DIR}"})
    runs = []
    for d in sorted(LOGS_DIR.iterdir(), reverse=True):
        if not d.is_dir():
            continue
        files = [f.name for f in d.iterdir()]
        runs.append({"name": d.name, "files": files})
    return {"runs": runs}


@app.get("/api/runs/{run_name}/plan")
def get_plan(run_name: str):
    path = _resolve_plan(LOGS_DIR / run_name)
    if path is None:
        raise HTTPException(404, "plan.json not found")
    return json.loads(path.read_text(encoding="utf-8"))


@app.get("/api/runs/{run_name}/report")
def get_report(run_name: str):
    run_dir = LOGS_DIR / run_name
    for f in run_dir.iterdir():
        if f.name.startswith("report_") and f.suffix == ".md":
            return {"content": f.read_text(encoding="utf-8"), "filename": f.name}
    raise HTTPException(404, "No report_*.md found")


@app.get("/api/runs/{run_name}/trajectory")
def get_trajectory(run_name: str):
    targets = _attempt_targets(LOGS_DIR / run_name)
    if not targets:
        raise HTTPException(404, "No task_*.json nor traces/ found")
    return {"attempts": [_build_attempt(t) for t in targets]}


@app.get("/api/runs/{run_name}/export")
def export_run(run_name: str):
    """Return a self-contained static HTML file for the given run."""
    from fastapi.responses import Response

    run_dir = LOGS_DIR / run_name
    if not run_dir.exists():
        raise HTTPException(404, "Run not found")

    # Collect plan
    plan_path = _resolve_plan(run_dir)
    plan_data = json.loads(plan_path.read_text(encoding="utf-8")) if plan_path else None

    # Collect report
    report_data = None
    for f in run_dir.iterdir():
        if f.name.startswith("report_") and f.suffix == ".md":
            report_data = {"content": f.read_text(encoding="utf-8"), "filename": f.name}
            break

    # Collect trajectory (same as get_trajectory)
    attempts = [_build_attempt(t) for t in _attempt_targets(run_dir)]

    static_data = {
        "run_name": run_name,
        "plan": plan_data,
        "report": report_data,
        "trajectory": {"attempts": attempts},
        "exported_at": __import__("datetime").datetime.now().isoformat(timespec="seconds"),
    }

    # Escape </script> inside embedded JSON to prevent parser confusion
    safe_json = json.dumps(static_data, ensure_ascii=False).replace("</script>", "<\\/script>")

    html = _build_static_html(run_name, safe_json)
    safe_name = re.sub(r"[^\w\-.]", "_", run_name)
    return Response(
        content=html,
        media_type="text/html; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{safe_name}.html"'},
    )


def _build_static_html(run_name: str, safe_json: str) -> str:
    """Build a fully self-contained HTML string with all data embedded."""
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>EulerMind · {run_name}</title>
{_SHARED_CSS}
<style>
  /* static-only overrides */
  body{{height:100vh;display:flex;flex-direction:column;overflow:hidden}}
  .main{{flex:1;display:flex;flex-direction:column;overflow:hidden}}
  .main-header{{padding:16px 24px 0;border-bottom:1px solid #e2e8f0;flex-shrink:0;background:#ffffff}}
  .main-header h2{{font-size:13px;font-weight:600;color:#475569;word-break:break-all;margin-bottom:8px}}
  .query-bar{{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:10px 14px;margin-bottom:12px}}
  .query-bar .query-label{{font-size:10px;font-weight:700;color:#94a3b8;text-transform:uppercase;letter-spacing:.8px;margin-bottom:5px}}
  .query-bar .query-text{{font-size:13px;color:#0f172a;line-height:1.55;word-break:break-word}}
  .main-content{{flex:1;overflow-y:auto;padding:24px;background:#f1f5f9}}
  .export-badge{{font-size:10px;color:#94a3b8;margin-left:auto}}
</style>
</head>
<body>
<nav>
  <span class="logo">◈ EulerMind</span>
  <span class="subtitle">Trajectory Export</span>
  <span class="export-badge" id="exported-at"></span>
</nav>
<div class="main">
  <div class="main-header">
    <h2 id="run-title"></h2>
    <div class="query-bar" id="query-bar" style="display:none">
      <div class="query-label">Query</div>
      <div class="query-text" id="query-text"></div>
    </div>
    <div class="tabs">
      <div class="tab active" onclick="switchTab('overview')">Overview</div>
      <div class="tab" onclick="switchTab('plan')">Plan</div>
      <div class="tab" onclick="switchTab('trajectory')">Trajectory</div>
      <div class="tab" onclick="switchTab('worker')">Worker Runs</div>
      <div class="tab" onclick="switchTab('report')">Report</div>
    </div>
  </div>
  <div class="main-content" id="main-content"></div>
</div>
<script>
const STATIC = {safe_json};

let activeTab = 'overview';
let activeAttempt = 0;
let logFilters = {{span_start:true,span_end:true,log_info:true,log_debug:false}};

document.getElementById('run-title').textContent = STATIC.run_name;
document.getElementById('exported-at').textContent = 'Exported ' + STATIC.exported_at;
// populate query bar from task_description
(function() {{
  const desc = STATIC?.trajectory?.attempts?.[0]?.task_meta?.task_description;
  if (desc) {{
    document.getElementById('query-text').textContent = desc;
    document.getElementById('query-bar').style.display = '';
  }}
}})();
switchTab('overview');

function switchTab(tab) {{
  activeTab = tab;
  document.querySelectorAll('.tab').forEach((el,i) => {{
    el.classList.toggle('active', ['overview','plan','trajectory','worker','report'][i] === tab);
  }});
  renderTab();
}}

function renderTab() {{
  const el = document.getElementById('main-content');
  if (activeTab === 'overview') renderOverview(el);
  else if (activeTab === 'plan') renderPlan(el);
  else if (activeTab === 'trajectory') renderTrajectory(el);
  else if (activeTab === 'worker') renderWorkerRuns(el);
  else if (activeTab === 'report') renderReport(el);
}}

function renderOverview(el) {{
  const traj = STATIC.trajectory;
  if (!traj || !traj.attempts.length) {{ el.innerHTML = err('No trajectory data'); return; }}
  let html = '';
  traj.attempts.forEach((attempt, i) => {{
    const m = attempt.task_meta;
    const status = m.status || 'unknown';
    const badgeClass = status==='completed'||status==='success' ? 'badge-green' : status==='failed'||status==='error' ? 'badge-red' : 'badge-yellow';
    const dur = m.start_time && m.end_time ? durationStr(m.start_time, m.end_time) : '—';
    const judgeClass = m.judge_result==='correct' ? 'badge-green' : m.judge_result==='incorrect' ? 'badge-red' : 'badge-gray';
    html += `<h3 style="color:#94a3b8;font-size:11px;letter-spacing:1px;text-transform:uppercase;margin-bottom:12px">Attempt ${{i+1}} · ${{attempt.filename}}</h3>`;
    html += '<div class="meta-grid">';
    html += metaCard('Status', `<span class="badge ${{badgeClass}}">${{status}}</span>`);
    html += metaCard('Judge Result', m.judge_result ? `<span class="badge ${{judgeClass}}">${{m.judge_result}}</span>` : '—');
    html += metaCard('Verifier', m.verifier_name || '—');
    html += metaCard('Start Time', m.start_time ? m.start_time.replace('T',' ').slice(0,19) : '—');
    html += metaCard('End Time', m.end_time ? m.end_time.replace('T',' ').slice(0,19) : '—');
    html += metaCard('Duration', dur);
    html += metaCard('Steps (total)', attempt.step_logs?.length ?? 0);
    if (m.final_boxed_answer) html += metaCard('Final Answer', `<span class="mono">${{escHtml(String(m.final_boxed_answer))}}</span>`);
    if (m.ground_truth) html += metaCard('Ground Truth', `<span class="mono">${{escHtml(String(m.ground_truth))}}</span>`);
    if (m.is_valid_box !== undefined) html += metaCard('Valid Box', m.is_valid_box ? '<span class="badge badge-green">Yes</span>' : '<span class="badge badge-red">No</span>');
    if (m.error) html += metaCard('Error', `<span style="color:#b91c1c">${{escHtml(String(m.error))}}</span>`);
    html += '</div>';
    if (Object.keys(attempt.agent_states).length) {{
      html += '<h3 style="color:#94a3b8;font-size:11px;letter-spacing:1px;text-transform:uppercase;margin:20px 0 10px">Agent States</h3>';
      for (const [name, state] of Object.entries(attempt.agent_states)) {{
        html += `<div class="agent-card"><div class="agent-name">${{escHtml(name)}}</div><div class="agent-stat">Message history: ${{state.message_count}} messages</div>${{state.summary ? `<div class="agent-summary">${{escHtml(state.summary)}}</div>` : ''}}</div>`;
      }}
    }}
    html += '<hr style="border-color:#e2e8f0;margin:24px 0">';
  }});
  el.innerHTML = html;
}}

function renderPlan(el) {{
  const plan = STATIC.plan;
  if (!plan) {{ el.innerHTML = err('No plan.json for this run'); return; }}
  const items = plan.items || [];
  if (!items.length) {{ el.innerHTML = err('plan.json has no items'); return; }}
  const statusColor = {{completed:'badge-green',failed:'badge-red',pending:'badge-yellow',running:'badge-blue',skipped:'badge-gray',done:'badge-green'}};
  let html = `<div style="margin-bottom:16px;color:#64748b;font-size:12px">${{items.length}} plan item${{items.length!==1?'s':''}}</div>`;
  html += items.map((item, i) => {{
    const sc = statusColor[item.status?.toLowerCase()] || 'badge-gray';
    return `<div class="plan-item"><div class="item-index">${{i+1}}</div><div class="item-body"><div class="item-id">${{escHtml(item.id||'')}}</div><div class="item-desc">${{escHtml(item.description||'(no description)')}}</div><div style="display:flex;align-items:center;gap:8px;margin:6px 0"><span class="badge ${{sc}}">${{escHtml(item.status||'unknown')}}</span></div>${{item.notes?`<div class="item-notes">${{escHtml(item.notes)}}</div>`:''}}</div></div>`;
  }}).join('');
  el.innerHTML = html;
}}

function renderTrajectory(el) {{
  const traj = STATIC.trajectory;
  if (!traj || !traj.attempts.length) {{ el.innerHTML = err('No trajectory data'); return; }}
  let html = '';
  if (traj.attempts.length > 1) {{
    html += '<div class="attempt-bar">' + traj.attempts.map((a,i) =>
      `<div class="attempt-btn${{i===activeAttempt?' active':''}}" onclick="setAttempt(${{i}})">${{a.filename.replace(/^task_[^_]+_/,'')}}</div>`
    ).join('') + '</div>';
  }}
  html += `<div class="filter-bar"><label>Show:</label>${{
    ['span_start','span_end','log_info','log_debug'].map(t =>
      `<label class="filter-check"><input type="checkbox" ${{logFilters[t]?'checked':''}} onchange="toggleFilter('${{t}}',this.checked)"> ${{t}}</label>`
    ).join('')
  }}</div>`;
  html += renderStepLogs(traj.attempts[activeAttempt].step_logs || []);
  el.innerHTML = html;
}}

function setAttempt(i) {{ activeAttempt = i; renderTab(); }}
function toggleFilter(type, val) {{ logFilters[type] = val; renderTab(); }}

function renderStepLogs(logs) {{
  let html = '<div class="timeline">';
  for (const entry of logs) {{
    if (!logFilters[entry.type]) continue;
    const t = entry.type;
    const dotColor = {{span_start:'#3b82f6',span_end:'#16a34a',log_info:'#22c55e',log_debug:'#9ca3af'}}[t] || '#94a3b8';
    const ts = entry.ts ? entry.ts.slice(11,19) : '';
    html += `<div class="tl-event"><div class="tl-dot" style="background:${{dotColor}};border-color:${{dotColor}}"></div><div class="tl-body ${{t.replace('_','-')}}"><div class="tl-header"><span class="tl-type type-${{t}}">${{t}}</span>`;
    if (entry.path) html += `<span class="tl-path">${{escHtml(entry.path)}}</span>`;
    if (entry.seq !== undefined) html += `<span class="tl-seq">#${{entry.seq}}</span>`;
    if (entry.duration_ms !== undefined) html += `<span class="tl-dur">${{entry.duration_ms}}ms</span>`;
    html += `<span class="tl-time">${{ts}}</span></div>`;
    if (entry.msg) html += `<div class="tl-msg${{t==='log_debug'?' debug':''}}">${{escHtml(entry.msg)}}</div>`;
    html += '</div></div>';
  }}
  return html + '</div>';
}}

function renderWorkerRuns(el) {{
  const traj = STATIC.trajectory;
  if (!traj || !traj.attempts.length) {{ el.innerHTML = err('No trajectory data'); return; }}
  const attempt = traj.attempts[activeAttempt] || traj.attempts[0];
  const workerRuns = attempt.worker_runs || {{}};
  const allRuns = Object.values(workerRuns).flat();
  if (!allRuns.length) {{ el.innerHTML = err('No worker_runs recorded. Run a new task to capture all worker invocations.'); return; }}

  let html = '';
  if (traj.attempts.length > 1) {{
    html += '<div class="attempt-bar">' + traj.attempts.map((a,i) =>
      `<div class="attempt-btn${{i===activeAttempt?' active':''}}" onclick="setAttempt(${{i}})">${{a.filename.replace(/^task_[^_]+_/,'')}}</div>`
    ).join('') + '</div>';
  }}

  for (const [agentName, runs] of Object.entries(workerRuns)) {{
    html += `<h3 style="color:#94a3b8;font-size:11px;letter-spacing:1px;text-transform:uppercase;margin-bottom:12px">${{escHtml(agentName)}} — ${{runs.length}} invocation${{runs.length!==1?'s':''}}</h3>`;
    runs.forEach((run, idx) => {{
      const msgs = run.message_history || [];
      const nonSystemMsgs = msgs.filter(m => m.role !== 'system');
      const dur = run.started_at && run.completed_at ? durationStr(run.started_at, run.completed_at) : '—';
      const bodyId = `wr-body-${{agentName}}-${{idx}}`;
      const toggleId = `wr-toggle-${{agentName}}-${{idx}}`;
      html += `<div class="worker-run-card">
        <div class="worker-run-header" onclick="toggleWorkerRun('${{bodyId}}','${{toggleId}}')">
          <div class="worker-run-index">${{run.run_index + 1}}</div>
          <div class="worker-run-meta">
            <strong>Call ${{run.run_index + 1}}</strong> &nbsp;·&nbsp; ${{nonSystemMsgs.length}} messages &nbsp;·&nbsp; ${{dur}}
            ${{run.summary ? `<div style="margin-top:3px;color:#64748b;font-size:11px">${{escHtml(run.summary.slice(0,120))}}${{run.summary.length>120?'…':''}}</div>` : ''}}
          </div>
          <span class="worker-run-toggle" id="${{toggleId}}">▶</span>
        </div>
        <div class="worker-run-body" id="${{bodyId}}">
          ${{renderWorkerMessages(msgs, `${{agentName}}-${{idx}}`)}}
        </div>
      </div>`;
    }});
  }}
  el.innerHTML = html;
}}

function toggleWorkerRun(bodyId, toggleId) {{
  const body = document.getElementById(bodyId);
  const toggle = document.getElementById(toggleId);
  if (!body) return;
  const open = body.classList.toggle('open');
  toggle.classList.toggle('open', open);
}}

function renderWorkerMessages(msgs, prefix) {{
  if (!msgs.length) return '<div style="color:#94a3b8;font-size:12px">No messages</div>';
  const showSysId = `show-sys-${{prefix}}`;
  let html = `<span class="show-system-toggle" onclick="toggleSystemMsgs('${{prefix}}')" id="${{showSysId}}">Show system message</span>`;
  msgs.forEach((msg, i) => {{
    const role = msg.role || 'unknown';
    const rawContent = typeof msg.content === 'string' ? msg.content
      : Array.isArray(msg.content) ? msg.content.map(c => c.text || '').join('\\n')
      : JSON.stringify(msg.content);
    const toolMatch = rawContent.match(/^([\\s\\S]*?)<use_mcp_tool>[\\s\\S]*<server_name>(.*?)<\\/server_name>[\\s\\S]*<tool_name>(.*?)<\\/tool_name>[\\s\\S]*<arguments>([\\s\\S]*?)<\\/arguments>[\\s\\S]*<\\/use_mcp_tool>$/);
    let displayContent = escHtml(rawContent);
    let toolHtml = '';
    if (toolMatch) {{
      const reasoning = toolMatch[1].trim();
      const server = toolMatch[2].trim();
      const toolName = toolMatch[3].trim();
      const args = toolMatch[4].trim();
      displayContent = escHtml(reasoning);
      toolHtml = `<div class="worker-tool-label">Tool Call</div><div class="worker-tool-call">${{escHtml(server)}}::${{escHtml(toolName)}}\\n${{escHtml(args)}}</div>`;
    }}
    html += `<div class="worker-msg ${{role}} sys-msg-${{prefix}}" style="${{role==='system'?'display:none':''}}">
      <div class="worker-msg-role">${{escHtml(role)}}</div>
      <div class="worker-msg-content">${{displayContent}}</div>
      ${{toolHtml}}
    </div>`;
  }});
  return html;
}}

function toggleSystemMsgs(prefix) {{
  const toggle = document.getElementById(`show-sys-${{prefix}}`);
  const msgs = document.querySelectorAll(`.sys-msg-${{prefix}}`);
  const anyVisible = [...msgs].some(m => m.style.display !== 'none');
  msgs.forEach(m => {{ m.style.display = anyVisible ? 'none' : ''; }});
  toggle.textContent = anyVisible ? 'Show system message' : 'Hide system message';
}}

function renderReport(el) {{
  const report = STATIC.report;
  if (!report) {{ el.innerHTML = err('No report for this run'); return; }}
  el.innerHTML = `<div style="font-size:11px;color:#94a3b8;margin-bottom:16px">${{escHtml(report.filename)}}</div><div class="markdown" id="md-content"></div>`;
  document.getElementById('md-content').innerHTML = parseMarkdown(report.content);
}}

{_SHARED_JS_HELPERS}
</script>
</body>
</html>"""


# ---------------------------------------------------------------------------
# Shared CSS/JS fragments reused by both live viewer and static export
# ---------------------------------------------------------------------------

_SHARED_CSS = """<style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f1f5f9;color:#0f172a}
  nav{background:#ffffff;border-bottom:1px solid #e2e8f0;padding:0 20px;height:52px;display:flex;align-items:center;gap:12px;flex-shrink:0;box-shadow:0 1px 3px rgba(0,0,0,.06)}
  nav .logo{font-size:18px;font-weight:700;color:#7c3aed;letter-spacing:.5px}
  nav .subtitle{font-size:12px;color:#64748b}
  .btn-export{margin-left:auto;padding:6px 14px;background:#7c3aed;color:#fff;border:none;border-radius:6px;font-size:12px;font-weight:600;cursor:pointer;transition:background .15s}
  .btn-export:hover{background:#6d28d9}
  .btn-export:disabled{background:#e2e8f0;color:#94a3b8;cursor:not-allowed}
  .tabs{display:flex;gap:2px}
  .tab{padding:8px 18px;font-size:13px;font-weight:500;cursor:pointer;border-radius:6px 6px 0 0;color:#64748b;transition:all .15s;border-bottom:2px solid transparent}
  .tab:hover{color:#475569;background:#f0f4f8}
  .tab.active{color:#7c3aed;border-bottom-color:#7c3aed;background:#ffffff}
  .empty{display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;gap:12px;color:#94a3b8}
  .empty p{font-size:14px}
  .badge{display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.5px}
  .badge-green{background:#dcfce7;color:#15803d}
  .badge-red{background:#fee2e2;color:#b91c1c}
  .badge-yellow{background:#fef3c7;color:#b45309}
  .badge-blue{background:#dbeafe;color:#1d4ed8}
  .badge-gray{background:#f1f5f9;color:#64748b}
  .meta-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;margin-bottom:24px}
  .meta-card{background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 16px;box-shadow:0 1px 3px rgba(0,0,0,.05)}
  .meta-card .label{font-size:11px;color:#94a3b8;margin-bottom:4px;text-transform:uppercase;letter-spacing:.5px}
  .meta-card .value{font-size:13px;color:#0f172a;word-break:break-all;line-height:1.5}
  .meta-card .value.mono{font-family:'SF Mono',Monaco,monospace;font-size:12px}
  .plan-item{background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:16px 18px;margin-bottom:10px;display:flex;gap:14px;align-items:flex-start;box-shadow:0 1px 3px rgba(0,0,0,.05)}
  .plan-item .item-index{width:28px;height:28px;border-radius:50%;background:#f1f5f9;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;color:#64748b;flex-shrink:0}
  .plan-item .item-body{flex:1}
  .plan-item .item-desc{font-size:13px;color:#334155;margin-bottom:6px;line-height:1.5}
  .plan-item .item-notes{font-size:12px;color:#64748b;line-height:1.4;background:#f8fafc;border-radius:6px;padding:8px 10px;white-space:pre-wrap}
  .plan-item .item-id{font-size:10px;color:#94a3b8;font-family:monospace;margin-bottom:4px}
  .timeline{position:relative;padding-left:24px}
  .timeline::before{content:'';position:absolute;left:8px;top:0;bottom:0;width:2px;background:#e2e8f0}
  .tl-event{position:relative;margin-bottom:4px}
  .tl-dot{position:absolute;left:-20px;top:6px;width:10px;height:10px;border-radius:50%;border:2px solid}
  .tl-body{background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:8px 12px;font-size:12px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
  .tl-body.span-start{border-color:#bfdbfe}
  .tl-body.span-end{border-color:#bbf7d0}
  .tl-body.log-debug{border-color:#e2e8f0}
  .tl-header{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
  .tl-type{font-size:10px;font-weight:700;letter-spacing:.5px;text-transform:uppercase;padding:1px 6px;border-radius:4px}
  .type-span_start{background:#dbeafe;color:#1d4ed8}
  .type-span_end{background:#dcfce7;color:#15803d}
  .type-log_info{background:#f0fdf4;color:#15803d}
  .type-log_debug{background:#f8fafc;color:#64748b;border:1px solid #e2e8f0}
  .tl-path{font-size:11px;color:#2563eb;font-family:monospace}
  .tl-time{font-size:10px;color:#94a3b8;margin-left:auto}
  .tl-dur{font-size:10px;color:#059669;font-weight:600}
  .tl-msg{margin-top:5px;color:#334155;line-height:1.5;white-space:pre-wrap;word-break:break-word}
  .tl-msg.debug{color:#64748b}
  .tl-seq{font-size:10px;color:#9ca3af;font-family:monospace}
  .agent-card{background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:16px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.05)}
  .agent-name{font-size:13px;font-weight:600;color:#7c3aed;margin-bottom:8px}
  .agent-stat{font-size:12px;color:#64748b;margin-bottom:4px}
  .agent-summary{font-size:12px;color:#475569;background:#f8fafc;padding:10px;border-radius:6px;white-space:pre-wrap;line-height:1.5;margin-top:8px;max-height:200px;overflow-y:auto}
  .attempt-bar{display:flex;gap:8px;margin-bottom:20px;flex-wrap:wrap}
  .attempt-btn{padding:5px 14px;border-radius:6px;font-size:12px;cursor:pointer;border:1px solid #e2e8f0;background:#f8fafc;color:#64748b;transition:all .15s}
  .attempt-btn:hover{border-color:#94a3b8;color:#334155}
  .attempt-btn.active{border-color:#7c3aed;background:#f5f3ff;color:#7c3aed}
  .filter-bar{display:flex;gap:8px;margin-bottom:16px;align-items:center;flex-wrap:wrap}
  .filter-bar label{font-size:12px;color:#64748b}
  .filter-check{display:flex;align-items:center;gap:4px;cursor:pointer;font-size:12px}
  .filter-check input{accent-color:#7c3aed}
  .worker-run-card{background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.05);overflow:hidden}
  .worker-run-header{display:flex;align-items:center;gap:10px;padding:12px 16px;cursor:pointer;user-select:none;background:#f8fafc;border-bottom:1px solid #e2e8f0}
  .worker-run-header:hover{background:#f1f5f9}
  .worker-run-index{width:24px;height:24px;border-radius:50%;background:#7c3aed;color:#fff;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;flex-shrink:0}
  .worker-run-meta{flex:1;font-size:12px;color:#475569}
  .worker-run-toggle{font-size:11px;color:#94a3b8;transition:transform .2s}
  .worker-run-toggle.open{transform:rotate(90deg)}
  .worker-run-body{display:none;padding:14px 16px}
  .worker-run-body.open{display:block}
  .worker-msg{border-radius:8px;padding:10px 12px;margin-bottom:8px;font-size:12px;line-height:1.55}
  .worker-msg.assistant{background:#f5f3ff;border:1px solid #ddd6fe}
  .worker-msg.user{background:#f0fdf4;border:1px solid #bbf7d0}
  .worker-msg.system{background:#f8fafc;border:1px solid #e2e8f0;display:none}
  .worker-msg-role{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;margin-bottom:5px;color:#7c3aed}
  .worker-msg.user .worker-msg-role{color:#15803d}
  .worker-msg.system .worker-msg-role{color:#94a3b8}
  .worker-msg-content{color:#334155;white-space:pre-wrap;word-break:break-word;max-height:300px;overflow-y:auto}
  .worker-tool-call{background:#fefce8;border:1px solid #fde68a;border-radius:6px;padding:8px 10px;margin-top:6px;font-size:11px;font-family:monospace;color:#92400e;white-space:pre-wrap;overflow-x:auto}
  .worker-tool-label{font-size:10px;font-weight:700;color:#b45309;margin-bottom:3px;text-transform:uppercase;letter-spacing:.5px}
  .show-system-toggle{font-size:11px;color:#7c3aed;cursor:pointer;margin-bottom:10px;display:inline-block}
  .show-system-toggle:hover{text-decoration:underline}
  .markdown{line-height:1.7;font-size:14px;color:#334155}
  .markdown h1,.markdown h2,.markdown h3{color:#0f172a;margin:20px 0 10px;font-weight:600}
  .markdown h1{font-size:22px;border-bottom:1px solid #e2e8f0;padding-bottom:8px}
  .markdown h2{font-size:18px}
  .markdown h3{font-size:15px;color:#475569}
  .markdown p{margin:8px 0}
  .markdown ul,.markdown ol{margin:8px 0 8px 20px}
  .markdown li{margin:4px 0}
  .markdown code{background:#f0f4f8;padding:1px 5px;border-radius:4px;font-family:monospace;font-size:12px;color:#7c3aed}
  .markdown pre{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;margin:10px 0;overflow-x:auto}
  .markdown pre code{background:none;padding:0;color:#334155;font-size:12px}
  .markdown blockquote{border-left:3px solid #7c3aed;padding-left:12px;color:#64748b;margin:8px 0}
  .markdown table{border-collapse:collapse;width:100%;margin:10px 0}
  .markdown th,.markdown td{border:1px solid #e2e8f0;padding:8px 12px;text-align:left}
  .markdown th{background:#f8fafc;font-weight:600}
  .markdown hr{border:none;border-top:1px solid #e2e8f0;margin:16px 0}
  .markdown strong{color:#0f172a}
  .markdown a{color:#2563eb;text-decoration:none}
  .markdown a:hover{text-decoration:underline}
  ::-webkit-scrollbar{width:6px;height:6px}
  ::-webkit-scrollbar-track{background:#f1f5f9}
  ::-webkit-scrollbar-thumb{background:#cbd5e1;border-radius:3px}
  ::-webkit-scrollbar-thumb:hover{background:#94a3b8}
</style>"""

_SHARED_JS_HELPERS = """
function metaCard(label, value) {
  return `<div class="meta-card"><div class="label">${label}</div><div class="value">${value}</div></div>`;
}
function escHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}
function err(msg) { return `<div class="empty"><p>${msg}</p></div>`; }
function durationStr(start, end) {
  try {
    const ms = new Date(end) - new Date(start);
    if (ms < 1000) return ms + 'ms';
    if (ms < 60000) return (ms/1000).toFixed(1) + 's';
    return Math.floor(ms/60000) + 'm ' + Math.floor((ms%60000)/1000) + 's';
  } catch { return '—'; }
}
function parseMarkdown(md) {
  if (!md) return '';
  let html = md
    .replace(/```([a-z]*)\\n([\\s\\S]*?)```/g, (_, lang, code) =>
      `<pre><code class="lang-${lang}">${escHtml(code.trim())}</code></pre>`)
    .replace(/`([^`\\n]+)`/g, (_, c) => `<code>${escHtml(c)}</code>`)
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    .replace(/\\*\\*(.+?)\\*\\*/g, '<strong>$1</strong>')
    .replace(/\\*(.+?)\\*/g, '<em>$1</em>')
    .replace(/^---$/gm, '<hr>')
    .replace(/^> (.+)$/gm, '<blockquote>$1</blockquote>')
    .replace(/^[-*+] (.+)$/gm, '<li>$1</li>')
    .replace(/^\\d+\\. (.+)$/gm, '<li>$1</li>')
    .replace(/\\[([^\\]]+)\\]\\(([^)]+)\\)/g, '<a href="$2" target="_blank">$1</a>')
    .replace(/\\n{2,}/g, '</p><p>');
  html = html.replace(/(<li>.*<\\/li>)/gs, '<ul>$1</ul>');
  return `<p>${html}</p>`;
}
"""


# ---------------------------------------------------------------------------
# Serve frontend
# ---------------------------------------------------------------------------

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8"/>
<meta name="viewport" content="width=device-width,initial-scale=1"/>
<title>EulerMind Trajectory Viewer</title>
<style>
  *{box-sizing:border-box;margin:0;padding:0}
  body{font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif;background:#f1f5f9;color:#0f172a;height:100vh;display:flex;flex-direction:column;overflow:hidden}

  /* ── Navbar ── */
  nav{background:#ffffff;border-bottom:1px solid #e2e8f0;padding:0 20px;height:52px;display:flex;align-items:center;gap:12px;flex-shrink:0;box-shadow:0 1px 3px rgba(0,0,0,.06)}
  nav .logo{font-size:18px;font-weight:700;color:#7c3aed;letter-spacing:.5px}
  nav .subtitle{font-size:12px;color:#64748b}
  .btn-export{margin-left:auto;padding:6px 14px;background:#7c3aed;color:#fff;border:none;border-radius:6px;font-size:12px;font-weight:600;cursor:pointer;transition:background .15s;display:none}
  .btn-export:hover{background:#6d28d9}
  .btn-export.visible{display:block}

  /* ── Layout ── */
  .workspace{display:flex;flex:1;overflow:hidden}

  /* ── Sidebar ── */
  .sidebar{width:280px;background:#e8edf5;border-right:1px solid #dde3ed;display:flex;flex-direction:column;flex-shrink:0}
  .sidebar-header{padding:14px 16px;font-size:11px;font-weight:600;color:#64748b;letter-spacing:1px;text-transform:uppercase;border-bottom:1px solid #dde3ed}
  .sidebar-search{padding:10px 12px;border-bottom:1px solid #dde3ed}
  .sidebar-search input{width:100%;background:#ffffff;border:1px solid #cbd5e1;border-radius:6px;padding:6px 10px;color:#0f172a;font-size:13px;outline:none}
  .sidebar-search input:focus{border-color:#7c3aed}
  .runs-list{flex:1;overflow-y:auto;padding:8px 0}
  .run-item{padding:10px 16px;cursor:pointer;border-left:3px solid transparent;transition:all .15s}
  .run-item:hover{background:#dde3ed;border-left-color:#94a3b8}
  .run-item.active{background:#ede9fe;border-left-color:#7c3aed}
  .run-item .run-name{font-size:12px;font-weight:500;color:#1e293b;line-height:1.4;word-break:break-all}
  .run-item .run-meta{font-size:11px;color:#64748b;margin-top:3px}
  .run-item .run-files{font-size:10px;color:#94a3b8;margin-top:2px}

  /* ── Main ── */
  .main{flex:1;display:flex;flex-direction:column;overflow:hidden}
  .main-header{padding:16px 24px 0;border-bottom:1px solid #e2e8f0;flex-shrink:0;background:#ffffff}
  .main-header h2{font-size:14px;font-weight:600;color:#475569;word-break:break-all;margin-bottom:8px}
  .query-bar{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:10px 14px;margin-bottom:12px;display:none}
  .query-bar.visible{display:block}
  .query-bar .query-label{font-size:10px;font-weight:700;color:#94a3b8;text-transform:uppercase;letter-spacing:.8px;margin-bottom:5px}
  .query-bar .query-text{font-size:13px;color:#0f172a;line-height:1.55;word-break:break-word}
  .tabs{display:flex;gap:2px}
  .tab{padding:8px 18px;font-size:13px;font-weight:500;cursor:pointer;border-radius:6px 6px 0 0;color:#64748b;transition:all .15s;border-bottom:2px solid transparent}
  .tab:hover{color:#475569;background:#f0f4f8}
  .tab.active{color:#7c3aed;border-bottom-color:#7c3aed;background:#ffffff}
  .main-content{flex:1;overflow-y:auto;padding:24px;background:#f1f5f9}

  /* ── Empty state ── */
  .empty{display:flex;flex-direction:column;align-items:center;justify-content:center;height:100%;gap:12px;color:#94a3b8}
  .empty svg{width:48px;height:48px;opacity:.3}
  .empty p{font-size:14px}

  /* ── Badges ── */
  .badge{display:inline-flex;align-items:center;padding:2px 8px;border-radius:999px;font-size:11px;font-weight:600;text-transform:uppercase;letter-spacing:.5px}
  .badge-green{background:#dcfce7;color:#15803d}
  .badge-red{background:#fee2e2;color:#b91c1c}
  .badge-yellow{background:#fef3c7;color:#b45309}
  .badge-blue{background:#dbeafe;color:#1d4ed8}
  .badge-gray{background:#f1f5f9;color:#64748b}

  /* ── Overview cards ── */
  .meta-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(220px,1fr));gap:12px;margin-bottom:24px}
  .meta-card{background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:14px 16px;box-shadow:0 1px 3px rgba(0,0,0,.05)}
  .meta-card .label{font-size:11px;color:#94a3b8;margin-bottom:4px;text-transform:uppercase;letter-spacing:.5px}
  .meta-card .value{font-size:13px;color:#0f172a;word-break:break-all;line-height:1.5}
  .meta-card .value.mono{font-family:'SF Mono',Monaco,monospace;font-size:12px}

  /* ── Plan items ── */
  .plan-item{background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:16px 18px;margin-bottom:10px;display:flex;gap:14px;align-items:flex-start;box-shadow:0 1px 3px rgba(0,0,0,.05)}
  .plan-item .item-index{width:28px;height:28px;border-radius:50%;background:#f1f5f9;display:flex;align-items:center;justify-content:center;font-size:12px;font-weight:700;color:#64748b;flex-shrink:0}
  .plan-item .item-body{flex:1}
  .plan-item .item-desc{font-size:13px;color:#334155;margin-bottom:6px;line-height:1.5}
  .plan-item .item-notes{font-size:12px;color:#64748b;line-height:1.4;background:#f8fafc;border-radius:6px;padding:8px 10px;white-space:pre-wrap}
  .plan-item .item-id{font-size:10px;color:#94a3b8;font-family:monospace;margin-bottom:4px}

  /* ── Trajectory timeline ── */
  .timeline{position:relative;padding-left:24px}
  .timeline::before{content:'';position:absolute;left:8px;top:0;bottom:0;width:2px;background:#e2e8f0}
  .tl-event{position:relative;margin-bottom:4px}
  .tl-dot{position:absolute;left:-20px;top:6px;width:10px;height:10px;border-radius:50%;border:2px solid}
  .tl-body{background:#ffffff;border:1px solid #e2e8f0;border-radius:8px;padding:8px 12px;font-size:12px;box-shadow:0 1px 2px rgba(0,0,0,.04)}
  .tl-body.span-start{border-color:#bfdbfe}
  .tl-body.span-end{border-color:#bbf7d0}
  .tl-body.log-info{border-color:#dcfce7}
  .tl-body.log-debug{border-color:#e2e8f0}
  .tl-header{display:flex;align-items:center;gap:8px;flex-wrap:wrap}
  .tl-type{font-size:10px;font-weight:700;letter-spacing:.5px;text-transform:uppercase;padding:1px 6px;border-radius:4px}
  .type-span_start{background:#dbeafe;color:#1d4ed8}
  .type-span_end{background:#dcfce7;color:#15803d}
  .type-log_info{background:#f0fdf4;color:#15803d}
  .type-log_debug{background:#f8fafc;color:#64748b;border:1px solid #e2e8f0}
  .tl-path{font-size:11px;color:#2563eb;font-family:monospace}
  .tl-time{font-size:10px;color:#94a3b8;margin-left:auto}
  .tl-dur{font-size:10px;color:#059669;font-weight:600}
  .tl-msg{margin-top:5px;color:#334155;line-height:1.5;white-space:pre-wrap;word-break:break-word}
  .tl-msg.debug{color:#64748b}

  .span-block{border-left:2px solid #bfdbfe;padding-left:12px;margin:2px 0}

  /* ── Agent states ── */
  .agent-card{background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;padding:16px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.05)}
  .agent-name{font-size:13px;font-weight:600;color:#7c3aed;margin-bottom:8px}
  .agent-stat{font-size:12px;color:#64748b;margin-bottom:4px}
  .agent-summary{font-size:12px;color:#475569;background:#f8fafc;padding:10px;border-radius:6px;white-space:pre-wrap;line-height:1.5;margin-top:8px;max-height:200px;overflow-y:auto}
  .worker-run-card{background:#ffffff;border:1px solid #e2e8f0;border-radius:10px;margin-bottom:12px;box-shadow:0 1px 3px rgba(0,0,0,.05);overflow:hidden}
  .worker-run-header{display:flex;align-items:center;gap:10px;padding:12px 16px;cursor:pointer;user-select:none;background:#f8fafc;border-bottom:1px solid #e2e8f0}
  .worker-run-header:hover{background:#f1f5f9}
  .worker-run-index{width:24px;height:24px;border-radius:50%;background:#7c3aed;color:#fff;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;flex-shrink:0}
  .worker-run-meta{flex:1;font-size:12px;color:#475569}
  .worker-run-toggle{font-size:11px;color:#94a3b8;transition:transform .2s}
  .worker-run-toggle.open{transform:rotate(90deg)}
  .worker-run-body{display:none;padding:14px 16px}
  .worker-run-body.open{display:block}
  .worker-msg{border-radius:8px;padding:10px 12px;margin-bottom:8px;font-size:12px;line-height:1.55}
  .worker-msg.assistant{background:#f5f3ff;border:1px solid #ddd6fe}
  .worker-msg.user{background:#f0fdf4;border:1px solid #bbf7d0}
  .worker-msg.system{background:#f8fafc;border:1px solid #e2e8f0;display:none}
  .worker-msg-role{font-size:10px;font-weight:700;text-transform:uppercase;letter-spacing:.5px;margin-bottom:5px;color:#7c3aed}
  .worker-msg.user .worker-msg-role{color:#15803d}
  .worker-msg.system .worker-msg-role{color:#94a3b8}
  .worker-msg-content{color:#334155;white-space:pre-wrap;word-break:break-word;max-height:300px;overflow-y:auto}
  .worker-tool-call{background:#fefce8;border:1px solid #fde68a;border-radius:6px;padding:8px 10px;margin-top:6px;font-size:11px;font-family:monospace;color:#92400e;white-space:pre-wrap;overflow-x:auto}
  .worker-tool-label{font-size:10px;font-weight:700;color:#b45309;margin-bottom:3px;text-transform:uppercase;letter-spacing:.5px}
  .show-system-toggle{font-size:11px;color:#7c3aed;cursor:pointer;margin-bottom:10px;display:inline-block}
  .show-system-toggle:hover{text-decoration:underline}
  .attempt-bar{display:flex;gap:8px;margin-bottom:20px;flex-wrap:wrap}
  .attempt-btn{padding:5px 14px;border-radius:6px;font-size:12px;cursor:pointer;border:1px solid #e2e8f0;background:#f8fafc;color:#64748b;transition:all .15s}
  .attempt-btn:hover{border-color:#94a3b8;color:#334155}
  .attempt-btn.active{border-color:#7c3aed;background:#f5f3ff;color:#7c3aed}

  /* ── Markdown ── */
  .markdown{line-height:1.7;font-size:14px;color:#334155}
  .markdown h1,.markdown h2,.markdown h3{color:#0f172a;margin:20px 0 10px;font-weight:600}
  .markdown h1{font-size:22px;border-bottom:1px solid #e2e8f0;padding-bottom:8px}
  .markdown h2{font-size:18px}
  .markdown h3{font-size:15px;color:#475569}
  .markdown p{margin:8px 0}
  .markdown ul,.markdown ol{margin:8px 0 8px 20px}
  .markdown li{margin:4px 0}
  .markdown code{background:#f0f4f8;padding:1px 5px;border-radius:4px;font-family:monospace;font-size:12px;color:#7c3aed}
  .markdown pre{background:#f8fafc;border:1px solid #e2e8f0;border-radius:8px;padding:14px;margin:10px 0;overflow-x:auto}
  .markdown pre code{background:none;padding:0;color:#334155;font-size:12px}
  .markdown blockquote{border-left:3px solid #7c3aed;padding-left:12px;color:#64748b;margin:8px 0}
  .markdown table{border-collapse:collapse;width:100%;margin:10px 0}
  .markdown th,.markdown td{border:1px solid #e2e8f0;padding:8px 12px;text-align:left}
  .markdown th{background:#f8fafc;font-weight:600}
  .markdown hr{border:none;border-top:1px solid #e2e8f0;margin:16px 0}
  .markdown strong{color:#0f172a}
  .markdown a{color:#2563eb;text-decoration:none}
  .markdown a:hover{text-decoration:underline}

  /* ── Scrollbar ── */
  ::-webkit-scrollbar{width:6px;height:6px}
  ::-webkit-scrollbar-track{background:#f1f5f9}
  ::-webkit-scrollbar-thumb{background:#cbd5e1;border-radius:3px}
  ::-webkit-scrollbar-thumb:hover{background:#94a3b8}

  /* ── Log filter bar ── */
  .filter-bar{display:flex;gap:8px;margin-bottom:16px;align-items:center;flex-wrap:wrap}
  .filter-bar label{font-size:12px;color:#64748b}
  .filter-check{display:flex;align-items:center;gap:4px;cursor:pointer;font-size:12px}
  .filter-check input{accent-color:#7c3aed}
  .tl-seq{font-size:10px;color:#9ca3af;font-family:monospace}
</style>
</head>
<body>

<nav>
  <span class="logo">◈ EulerMind</span>
  <span class="subtitle">Trajectory Viewer</span>
  <button class="btn-export" id="btn-export" onclick="exportCurrentRun()">↓ Export HTML</button>
</nav>

<div class="workspace">
  <!-- Sidebar -->
  <aside class="sidebar">
    <div class="sidebar-header">Test Runs</div>
    <div class="sidebar-search">
      <input id="search" type="text" placeholder="Filter runs…" oninput="filterRuns(this.value)"/>
    </div>
    <div class="runs-list" id="runs-list">
      <div class="empty" style="padding:24px 16px;height:auto">
        <p style="font-size:12px">Loading…</p>
      </div>
    </div>
  </aside>

  <!-- Main -->
  <div class="main">
    <div class="main-header" id="main-header" style="display:none">
      <h2 id="run-title"></h2>
      <div class="query-bar" id="query-bar">
        <div class="query-label">Query</div>
        <div class="query-text" id="query-text"></div>
      </div>
      <div class="tabs">
        <div class="tab active" onclick="switchTab('overview')">Overview</div>
        <div class="tab" onclick="switchTab('plan')">Plan</div>
        <div class="tab" onclick="switchTab('trajectory')">Trajectory</div>
        <div class="tab" onclick="switchTab('worker')">Worker Runs</div>
        <div class="tab" onclick="switchTab('report')">Report</div>
      </div>
    </div>
    <div class="main-content" id="main-content">
      <div class="empty">
        <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.5">
          <path d="M9 12h6m-3-3v6M3 12a9 9 0 1118 0 9 9 0 01-18 0z"/>
        </svg>
        <p>选择左侧测试运行以查看轨迹</p>
      </div>
    </div>
  </div>
</div>

<script>
let allRuns = [];
let activeRun = null;
let activeTab = 'overview';
let trajectoryData = null;
let activeAttempt = 0;
let logFilters = {span_start:true, span_end:true, log_info:true, log_debug:false};

// ── Bootstrap ─────────────────────────────────────────────────────────────
async function init() {
  const r = await fetch('/api/runs');
  const data = await r.json();
  allRuns = data.runs || [];
  renderSidebar(allRuns);
}

function filterRuns(q) {
  q = q.toLowerCase();
  renderSidebar(allRuns.filter(r => r.name.toLowerCase().includes(q)));
}

// ── Sidebar ────────────────────────────────────────────────────────────────
function renderSidebar(runs) {
  const el = document.getElementById('runs-list');
  if (!runs.length) { el.innerHTML = '<div class="empty" style="padding:24px 16px;height:auto"><p style="font-size:12px">No runs found</p></div>'; return; }
  el.innerHTML = runs.map(r => {
    const hasReport = r.files.some(f => f.startsWith('report_'));
    const taskFiles = r.files.filter(f => /^task_.+\.json$/.test(f));
    const ts = r.name.match(/(\d{8}_\d{6})$/)?.[1] || '';
    const tsFormatted = ts ? ts.slice(0,4)+'-'+ts.slice(4,6)+'-'+ts.slice(6,8)+' '+ts.slice(9,11)+':'+ts.slice(11,13)+':'+ts.slice(13) : '';
    return `<div class="run-item${activeRun===r.name?' active':''}" onclick="selectRun('${encodeURIComponent(r.name)}')">
      <div class="run-name">${r.name.replace(/_\d{8}_\d{6}$/, '')}</div>
      <div class="run-meta">${tsFormatted}</div>
      <div class="run-files">${r.files.length} file${r.files.length!==1?'s':''} · ${taskFiles.length} attempt${taskFiles.length!==1?'s':''} ${hasReport?'· report':''}
      </div>
    </div>`;
  }).join('');
}

// ── Tab switching ──────────────────────────────────────────────────────────
function switchTab(tab) {
  activeTab = tab;
  document.querySelectorAll('.tab').forEach((el,i) => {
    el.classList.toggle('active', ['overview','plan','trajectory','worker','report'][i] === tab);
  });
  renderTab();
}

async function selectRun(encodedName) {
  activeRun = decodeURIComponent(encodedName);
  activeAttempt = 0;
  trajectoryData = null;
  // show export button
  document.getElementById('btn-export').classList.add('visible');
  // update sidebar highlight
  document.querySelectorAll('.run-item').forEach(el => {
    el.classList.toggle('active', el.querySelector('.run-name').textContent.trim() === activeRun.replace(/_\d{8}_\d{6}$/, '').trim());
  });
  document.getElementById('main-header').style.display = '';
  document.getElementById('run-title').textContent = activeRun;
  // fetch trajectory early to populate query bar and cache for tabs
  try {
    const r = await fetch(`/api/runs/${encodeURIComponent(activeRun)}/trajectory`);
    trajectoryData = await r.json();
    const desc = trajectoryData?.attempts?.[0]?.task_meta?.task_description;
    const qbar = document.getElementById('query-bar');
    const qtext = document.getElementById('query-text');
    if (desc) { qtext.textContent = desc; qbar.classList.add('visible'); }
    else { qbar.classList.remove('visible'); }
  } catch(_) {}
  switchTab('overview');
}

async function renderTab() {
  const el = document.getElementById('main-content');
  el.innerHTML = '<div class="empty"><p>Loading…</p></div>';
  if (activeTab === 'overview') await renderOverview(el);
  else if (activeTab === 'plan') await renderPlan(el);
  else if (activeTab === 'trajectory') await renderTrajectory(el);
  else if (activeTab === 'worker') await renderWorkerRuns(el);
  else if (activeTab === 'report') await renderReport(el);
}

// ── Overview ───────────────────────────────────────────────────────────────
async function renderOverview(el) {
  let traj = trajectoryData;
  if (!traj) {
    try {
      const r = await fetch(`/api/runs/${encodeURIComponent(activeRun)}/trajectory`);
      traj = await r.json();
      trajectoryData = traj;
    } catch(e) { el.innerHTML = err('Failed to load trajectory'); return; }
  }

  let html = '';
  traj.attempts.forEach((attempt, i) => {
    const m = attempt.task_meta;
    const status = m.status || 'unknown';
    const badgeClass = status==='completed'||status==='success' ? 'badge-green' : status==='failed'||status==='error' ? 'badge-red' : 'badge-yellow';
    const dur = m.start_time && m.end_time ? durationStr(m.start_time, m.end_time) : '—';
    const judgeClass = m.judge_result==='correct' ? 'badge-green' : m.judge_result==='incorrect' ? 'badge-red' : 'badge-gray';

    html += `<h3 style="color:#94a3b8;font-size:11px;letter-spacing:1px;text-transform:uppercase;margin-bottom:12px">Attempt ${i+1} · ${attempt.filename}</h3>`;
    html += `<div class="meta-grid">`;
    html += metaCard('Status', `<span class="badge ${badgeClass}">${status}</span>`);
    html += metaCard('Judge Result', m.judge_result ? `<span class="badge ${judgeClass}">${m.judge_result}</span>` : '—');
    html += metaCard('Verifier', m.verifier_name || '—');
    html += metaCard('Start Time', m.start_time ? m.start_time.replace('T',' ').slice(0,19) : '—');
    html += metaCard('End Time', m.end_time ? m.end_time.replace('T',' ').slice(0,19) : '—');
    html += metaCard('Duration', dur);
    html += metaCard('Steps (total)', attempt.step_logs?.length ?? 0);
    if (m.final_boxed_answer) html += metaCard('Final Answer', `<span class="mono">${escHtml(String(m.final_boxed_answer))}</span>`);
    if (m.ground_truth) html += metaCard('Ground Truth', `<span class="mono">${escHtml(String(m.ground_truth))}</span>`);
    if (m.is_valid_box !== undefined) html += metaCard('Valid Box', m.is_valid_box ? '<span class="badge badge-green">Yes</span>' : '<span class="badge badge-red">No</span>');
    if (m.error) html += metaCard('Error', `<span style="color:#b91c1c">${escHtml(String(m.error))}</span>`);
    html += `</div>`;

    // Agent summaries
    if (Object.keys(attempt.agent_states).length) {
      html += `<h3 style="color:#94a3b8;font-size:11px;letter-spacing:1px;text-transform:uppercase;margin:20px 0 10px">Agent States</h3>`;
      for (const [name, state] of Object.entries(attempt.agent_states)) {
        html += `<div class="agent-card">
          <div class="agent-name">${escHtml(name)}</div>
          <div class="agent-stat">Message history: ${state.message_count} messages</div>
          ${state.summary ? `<div class="agent-summary">${escHtml(state.summary)}</div>` : ''}
        </div>`;
      }
    }
    html += `<hr style="border-color:#e2e8f0;margin:24px 0">`;
  });

  el.innerHTML = html;
}

function metaCard(label, value) {
  return `<div class="meta-card"><div class="label">${label}</div><div class="value">${value}</div></div>`;
}

// ── Plan ───────────────────────────────────────────────────────────────────
async function renderPlan(el) {
  let plan;
  try {
    const r = await fetch(`/api/runs/${encodeURIComponent(activeRun)}/plan`);
    if (!r.ok) throw new Error('not found');
    plan = await r.json();
  } catch(e) { el.innerHTML = err('No plan.json found for this run'); return; }

  const items = plan.items || [];
  if (!items.length) { el.innerHTML = err('plan.json has no items'); return; }

  const statusColor = {completed:'badge-green', failed:'badge-red', pending:'badge-yellow', running:'badge-blue', skipped:'badge-gray'};
  let html = `<div style="margin-bottom:16px;color:#64748b;font-size:12px">${items.length} plan item${items.length!==1?'s':''}</div>`;
  html += items.map((item, i) => {
    const sc = statusColor[item.status?.toLowerCase()] || 'badge-gray';
    return `<div class="plan-item">
      <div class="item-index">${i+1}</div>
      <div class="item-body">
        <div class="item-id">${escHtml(item.id || '')}</div>
        <div class="item-desc">${escHtml(item.description || '(no description)')}</div>
        <div style="display:flex;align-items:center;gap:8px;margin:6px 0">
          <span class="badge ${sc}">${escHtml(item.status || 'unknown')}</span>
        </div>
        ${item.notes ? `<div class="item-notes">${escHtml(item.notes)}</div>` : ''}
      </div>
    </div>`;
  }).join('');
  el.innerHTML = html;
}

// ── Trajectory ─────────────────────────────────────────────────────────────
async function renderTrajectory(el) {
  if (!trajectoryData) {
    try {
      const r = await fetch(`/api/runs/${encodeURIComponent(activeRun)}/trajectory`);
      trajectoryData = await r.json();
    } catch(e) { el.innerHTML = err('Failed to load trajectory'); return; }
  }

  const attempts = trajectoryData.attempts || [];
  if (!attempts.length) { el.innerHTML = err('No trajectory data'); return; }

  let html = '';
  if (attempts.length > 1) {
    html += '<div class="attempt-bar">' + attempts.map((a,i) =>
      `<div class="attempt-btn${i===activeAttempt?' active':''}" onclick="setAttempt(${i})">${a.filename.replace(/^task_[^_]+_/,'')}</div>`
    ).join('') + '</div>';
  }

  // Filter controls
  html += `<div class="filter-bar">
    <label>Show:</label>
    ${['span_start','span_end','log_info','log_debug'].map(t =>
      `<label class="filter-check"><input type="checkbox" ${logFilters[t]?'checked':''} onchange="toggleFilter('${t}',this.checked)"> ${t}</label>`
    ).join('')}
  </div>`;

  html += renderStepLogs(attempts[activeAttempt].step_logs || []);
  el.innerHTML = html;
}

function setAttempt(i) {
  activeAttempt = i;
  renderTab();
}

function toggleFilter(type, val) {
  logFilters[type] = val;
  renderTab();
}

function renderStepLogs(logs) {
  let html = '<div class="timeline">';
  for (const entry of logs) {
    if (!logFilters[entry.type]) continue;
    const t = entry.type;
    const dotColor = {span_start:'#3b82f6',span_end:'#16a34a',log_info:'#22c55e',log_debug:'#9ca3af'}[t] || '#94a3b8';
    const ts = entry.ts ? entry.ts.slice(11,19) : '';
    html += `<div class="tl-event">
      <div class="tl-dot" style="background:${dotColor};border-color:${dotColor}"></div>
      <div class="tl-body ${t.replace('_','-')}">
        <div class="tl-header">
          <span class="tl-type type-${t}">${t}</span>`;
    if (entry.path) html += `<span class="tl-path">${escHtml(entry.path)}</span>`;
    if (entry.seq !== undefined) html += `<span class="tl-seq">#${entry.seq}</span>`;
    if (entry.duration_ms !== undefined) html += `<span class="tl-dur">${entry.duration_ms}ms</span>`;
    html += `<span class="tl-time">${ts}</span>
        </div>`;
    if (entry.msg) html += `<div class="tl-msg${t==='log_debug'?' debug':''}">${escHtml(entry.msg)}</div>`;
    html += `</div></div>`;
  }
  html += '</div>';
  return html;
}

// ── Worker Runs ────────────────────────────────────────────────────────────
async function renderWorkerRuns(el) {
  let traj = trajectoryData;
  if (!traj) {
    try {
      const r = await fetch(`/api/runs/${encodeURIComponent(activeRun)}/trajectory`);
      traj = await r.json();
      trajectoryData = traj;
    } catch(e) { el.innerHTML = err('Failed to load trajectory'); return; }
  }

  const attempt = traj.attempts[activeAttempt] || traj.attempts[0];
  if (!attempt) { el.innerHTML = err('No trajectory data'); return; }

  const workerRuns = attempt.worker_runs || {};
  const allRuns = Object.values(workerRuns).flat();

  if (!allRuns.length) {
    el.innerHTML = err('No worker_runs recorded. Run a new task to capture all worker invocations.');
    return;
  }

  let html = '';
  if (traj.attempts.length > 1) {
    html += '<div class="attempt-bar">' + traj.attempts.map((a,i) =>
      `<div class="attempt-btn${i===activeAttempt?' active':''}" onclick="setAttempt(${i})">${a.filename.replace(/^task_[^_]+_/,'')}</div>`
    ).join('') + '</div>';
  }

  for (const [agentName, runs] of Object.entries(workerRuns)) {
    html += `<h3 style="color:#94a3b8;font-size:11px;letter-spacing:1px;text-transform:uppercase;margin-bottom:12px">${escHtml(agentName)} — ${runs.length} invocation${runs.length!==1?'s':''}</h3>`;
    runs.forEach((run, idx) => {
      const msgs = run.message_history || [];
      const nonSystemMsgs = msgs.filter(m => m.role !== 'system');
      const dur = run.started_at && run.completed_at ? durationStr(run.started_at, run.completed_at) : '—';
      const bodyId = `wr-body-${agentName}-${idx}`;
      const toggleId = `wr-toggle-${agentName}-${idx}`;
      html += `<div class="worker-run-card">
        <div class="worker-run-header" onclick="toggleWorkerRun('${bodyId}','${toggleId}')">
          <div class="worker-run-index">${run.run_index + 1}</div>
          <div class="worker-run-meta">
            <strong>Call ${run.run_index + 1}</strong> &nbsp;·&nbsp; ${nonSystemMsgs.length} messages &nbsp;·&nbsp; ${dur}
            ${run.summary ? `<div style="margin-top:3px;color:#64748b;font-size:11px">${escHtml(run.summary.slice(0,120))}${run.summary.length>120?'…':''}</div>` : ''}
          </div>
          <span class="worker-run-toggle" id="${toggleId}">▶</span>
        </div>
        <div class="worker-run-body" id="${bodyId}">
          ${renderWorkerMessages(msgs, `${agentName}-${idx}`)}
        </div>
      </div>`;
    });
  }

  el.innerHTML = html;
}

function toggleWorkerRun(bodyId, toggleId) {
  const body = document.getElementById(bodyId);
  const toggle = document.getElementById(toggleId);
  if (!body) return;
  const open = body.classList.toggle('open');
  toggle.classList.toggle('open', open);
}

function renderWorkerMessages(msgs, prefix) {
  if (!msgs.length) return '<div style="color:#94a3b8;font-size:12px">No messages</div>';
  const showSysId = `show-sys-${prefix}`;
  let html = `<span class="show-system-toggle" onclick="toggleSystemMsgs('${prefix}')" id="${showSysId}">Show system message</span>`;
  msgs.forEach((msg, i) => {
    const role = msg.role || 'unknown';
    const rawContent = typeof msg.content === 'string' ? msg.content
      : Array.isArray(msg.content) ? msg.content.map(c => c.text || '').join('\\n')
      : JSON.stringify(msg.content);

    // Split tool call XML from reasoning text
    const toolMatch = rawContent.match(/^([\\s\\S]*?)<use_mcp_tool>[\\s\\S]*<server_name>(.*?)<\\/server_name>[\\s\\S]*<tool_name>(.*?)<\\/tool_name>[\\s\\S]*<arguments>([\\s\\S]*?)<\\/arguments>[\\s\\S]*<\\/use_mcp_tool>$/);
    let displayContent = escHtml(rawContent);
    let toolHtml = '';
    if (toolMatch) {
      const reasoning = toolMatch[1].trim();
      const server = toolMatch[2].trim();
      const toolName = toolMatch[3].trim();
      const args = toolMatch[4].trim();
      displayContent = escHtml(reasoning);
      toolHtml = `<div class="worker-tool-label">Tool Call</div><div class="worker-tool-call">${escHtml(server)}::${escHtml(toolName)}\\n${escHtml(args)}</div>`;
    }

    html += `<div class="worker-msg ${role} sys-msg-${prefix}" style="${role==='system'?'display:none':''}">
      <div class="worker-msg-role">${escHtml(role)}</div>
      <div class="worker-msg-content">${displayContent}</div>
      ${toolHtml}
    </div>`;
  });
  return html;
}

function toggleSystemMsgs(prefix) {
  const toggle = document.getElementById(`show-sys-${prefix}`);
  const msgs = document.querySelectorAll(`.sys-msg-${prefix}`);
  const anyVisible = [...msgs].some(m => m.style.display !== 'none');
  msgs.forEach(m => { m.style.display = anyVisible ? 'none' : ''; });
  toggle.textContent = anyVisible ? 'Show system message' : 'Hide system message';
}

// ── Report ─────────────────────────────────────────────────────────────────
async function renderReport(el) {
  let report;
  try {
    const r = await fetch(`/api/runs/${encodeURIComponent(activeRun)}/report`);
    if (!r.ok) throw new Error('not found');
    report = await r.json();
  } catch(e) { el.innerHTML = err('No report found for this run'); return; }

  el.innerHTML = `<div style="font-size:11px;color:#94a3b8;margin-bottom:16px">${escHtml(report.filename)}</div>
    <div class="markdown" id="md-content"></div>`;
  document.getElementById('md-content').innerHTML = parseMarkdown(report.content);
}

// ── Minimal Markdown parser ────────────────────────────────────────────────
function parseMarkdown(md) {
  if (!md) return '';
  let html = md
    // code blocks
    .replace(/```([a-z]*)\n([\s\S]*?)```/g, (_, lang, code) =>
      `<pre><code class="lang-${lang}">${escHtml(code.trim())}</code></pre>`)
    // inline code
    .replace(/`([^`\n]+)`/g, (_, c) => `<code>${escHtml(c)}</code>`)
    // headings
    .replace(/^### (.+)$/gm, '<h3>$1</h3>')
    .replace(/^## (.+)$/gm, '<h2>$1</h2>')
    .replace(/^# (.+)$/gm, '<h1>$1</h1>')
    // bold
    .replace(/\*\*(.+?)\*\*/g, '<strong>$1</strong>')
    // italic
    .replace(/\*(.+?)\*/g, '<em>$1</em>')
    // hr
    .replace(/^---$/gm, '<hr>')
    // blockquote
    .replace(/^> (.+)$/gm, '<blockquote>$1</blockquote>')
    // unordered list items
    .replace(/^[-*+] (.+)$/gm, '<li>$1</li>')
    // ordered list items
    .replace(/^\d+\. (.+)$/gm, '<li>$1</li>')
    // links
    .replace(/\[([^\]]+)\]\(([^)]+)\)/g, '<a href="$2" target="_blank">$1</a>')
    // line breaks → paragraphs
    .replace(/\n{2,}/g, '</p><p>')
    ;
  // wrap consecutive <li> in <ul>
  html = html.replace(/(<li>.*<\/li>)/gs, '<ul>$1</ul>');
  return `<p>${html}</p>`;
}

// ── Helpers ────────────────────────────────────────────────────────────────
function escHtml(s) {
  return String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;');
}

function err(msg) {
  return `<div class="empty"><p>${msg}</p></div>`;
}

function durationStr(start, end) {
  try {
    const ms = new Date(end) - new Date(start);
    if (ms < 1000) return ms + 'ms';
    if (ms < 60000) return (ms/1000).toFixed(1) + 's';
    return Math.floor(ms/60000) + 'm ' + Math.floor((ms%60000)/1000) + 's';
  } catch { return '—'; }
}

init();

// ── Export ─────────────────────────────────────────────────────────────────
function exportCurrentRun() {
  if (!activeRun) return;
  const btn = document.getElementById('btn-export');
  btn.textContent = 'Exporting…';
  btn.disabled = true;
  const a = document.createElement('a');
  a.href = `/api/runs/${encodeURIComponent(activeRun)}/export`;
  a.download = activeRun.replace(/[^\w\-.]/g, '_') + '.html';
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  setTimeout(() => { btn.textContent = '↓ Export HTML'; btn.disabled = false; }, 1500);
}
</script>
</body>
</html>
"""


@app.get("/", response_class=HTMLResponse)
def frontend():
    return HTML


# ---------------------------------------------------------------------------
# CLI entry point
# ---------------------------------------------------------------------------

def main():
    global LOGS_DIR
    parser = argparse.ArgumentParser(description="EulerMind Trajectory Viewer")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--logs-dir", default=str(DEFAULT_LOGS_DIR), help="Path to single_task_tests directory")
    parser.add_argument("--no-browser", action="store_true")
    args = parser.parse_args()

    LOGS_DIR = Path(args.logs_dir)
    if not LOGS_DIR.exists():
        print(f"[warn] logs dir not found: {LOGS_DIR}", file=sys.stderr)

    url = f"http://{args.host}:{args.port}"
    print(f"  Trajectory Viewer → {url}")
    print(f"  Logs dir: {LOGS_DIR}")

    if not args.no_browser:
        import threading, time
        threading.Timer(1.0, lambda: webbrowser.open(url)).start()

    uvicorn.run(app, host=args.host, port=args.port, log_level="warning")


if __name__ == "__main__":
    main()

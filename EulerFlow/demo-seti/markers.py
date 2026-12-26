"""Regenerate edit markers from the SETI web session without changing the run."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

here = Path(__file__).resolve().parent
session = json.loads((here.parent / "web_app/sessions/task_963d363d3f88.json").read_text())
start = datetime.fromisoformat(session["created_at"]).replace(tzinfo=timezone.utc)
local = timezone(timedelta(hours=8))
rows = ["# SETI 剪辑时间表", "", "时间按上海时区显示。相对时间从任务提交开始，非视频时间码。",
        "", "| 本机时间 | 相对时间 | 角色 | 事件 |", "|---|---|---|---|"]


def mark(when, agent, event):
    seconds = int((when - start).total_seconds())
    rows.append(f"| {when.astimezone(local):%H:%M:%S} | {seconds // 60:02}:{seconds % 60:02} | {agent} | {event} |")


mark(start, "EulerFlow", "任务提交")
for path in sorted(Path(session["log_path"]).glob("task_" + session["id"] + "_attempt*.json")):
    for event in json.loads(path.read_text())["events"]:
        when = datetime.fromisoformat(event["ts"].replace("Z", "+00:00"))
        agent = event.get("agent") or "EulerFlow"
        if event["kind"] == "agent_run":
            mark(when, agent, "启动" if event["phase"] == "start" else "结束")
        elif event["kind"] == "message" and event["phase"] == "append":
            content = event["payload"].get("content")
            for block in content if isinstance(content, list) else []:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    mark(when, agent, block["name"].split("__")[-1])
if session["status"] in {"failed", "completed", "cancelled"}:
    mark(datetime.fromisoformat(session["updated_at"]).replace(tzinfo=timezone.utc), "EulerFlow", session["status"])
(here / "markers.md").write_text("\n".join(rows) + "\n")
print(session["status"], len(rows) - 5, rows[-1])

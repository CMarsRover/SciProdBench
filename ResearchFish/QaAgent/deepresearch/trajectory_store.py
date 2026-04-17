"""
Trajectory Store: Simple file-based storage for trajectories.
"""

import json
from pathlib import Path
from models import Trajectory


class TrajectoryStore:

    def __init__(self, base_path: str):
        self.base = Path(base_path)
        self.base.mkdir(parents=True, exist_ok=True)

    def save_checkpoint(self, tau: Trajectory):
        path = self.base / f"{tau.id}.checkpoint.json"
        self._write(path, tau)

    def save_final(self, tau: Trajectory):
        cp = self.base / f"{tau.id}.checkpoint.json"
        final = self.base / f"{tau.id}.final.json"
        self._write(final, tau)
        if cp.exists():
            cp.unlink()

    def load(self, tid: str) -> Trajectory | None:
        for suffix in [".final.json", ".checkpoint.json"]:
            path = self.base / f"{tid}{suffix}"
            if path.exists():
                return self._read(path)
        return None

    def list_completed(self, quality_filter: str = None, limit: int = 50) -> list[dict]:
        results = []
        for f in sorted(self.base.glob("*.final.json"), reverse=True):
            if len(results) >= limit:
                break
            data = json.loads(f.read_text())
            if quality_filter and data.get("quality_tier") != quality_filter:
                continue
            results.append({
                "trajectory_id": data["id"],
                "quality_tier": data.get("quality_tier"),
                "score": data.get("scores", {}).get("overall", 0),
                "iterations": data.get("iter", 0),
                "question": data.get("Q", "")[:100],
            })
        return results

    def _write(self, path: Path, tau: Trajectory):
        data = self._serialize(tau)
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2, default=str))

    def _read(self, path: Path) -> Trajectory:
        data = json.loads(path.read_text())
        tau = Trajectory(id=data["id"], Q=data["Q"])
        for k, v in data.items():
            if hasattr(tau, k):
                setattr(tau, k, v)
        return tau

    def _serialize(self, tau: Trajectory) -> dict:
        """Convert trajectory to JSON-serializable dict."""
        d = {}
        for k, v in tau.__dict__.items():
            if v is None:
                d[k] = None
            elif isinstance(v, set):
                d[k] = list(v)
            elif hasattr(v, "to_dict"):
                d[k] = v.to_dict()
            elif hasattr(v, "summary"):
                d[k] = v.summary()
            elif hasattr(v, "__dict__") and not isinstance(v, (str, int, float, bool, list, dict)):
                d[k] = str(v)
            else:
                d[k] = v
        return d

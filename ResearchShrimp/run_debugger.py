"""
run_debugger.py — Entry point for ResearchShrimp real-time debugger.

Usage:
    cd ResearchShrimp
    pip install fastapi uvicorn
    python ../run_debugger.py

Then open http://localhost:8765 in your browser.
"""

import logging
import os
import sys
from pathlib import Path

# Ensure ResearchShrimp is on the path when run from project root
_HERE = Path(__file__).parent
_RS   = _HERE / "ResearchShrimp"
if _RS.exists():
    sys.path.insert(0, str(_RS))
else:
    # Already running from inside ResearchShrimp/
    sys.path.insert(0, str(_HERE))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)

if __name__ == "__main__":
    import uvicorn

    host = os.environ.get("DEBUGGER_HOST", "0.0.0.0")
    port = int(os.environ.get("DEBUGGER_PORT", "8765"))

    print(f"\n  ResearchShrimp Debugger")
    print(f"  ━━━━━━━━━━━━━━━━━━━━━━━━━━")
    print(f"  http://localhost:{port}\n")

    uvicorn.run(
        "debugger.server:app",
        host=host,
        port=port,
        reload=False,
        log_level="info",
    )

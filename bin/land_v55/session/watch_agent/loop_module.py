host: object  # bin/watch-agent's globals (set by it before this file runs) or bin/codeteam's namespace (set by bind in land_v55/session/__init__.py): read at call time

import importlib
import sys
from pathlib import Path

# The loop's package lives in <repo>/v2, on no tool's import path by default; bin/codeteam-type-all puts it there the
# same way. This file is <repo>/bin/land_v55/session/watch_agent/loop_module.py.
V2 = Path(__file__).resolve().parents[4] / "v2"


def loop_module(name: str):
    """Load a codeteam2 program module with <repo>/v2 on sys.path. Import dan packages directly."""
    if str(V2) not in sys.path:
        sys.path.insert(0, str(V2))
    return importlib.import_module(f"codeteam2.{name}")

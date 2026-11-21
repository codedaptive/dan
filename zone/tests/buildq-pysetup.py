"""The one setup of the build queue's integration scripts in zone/tests/integration (disk-and-gate.py, queue-sweeper.py,
slot-same-build.py), loaded with runpy.run_path: load() reads one of bin's scripts as a module. Not a test file by name,
so neither pytest nor zone-tool runs it."""
import importlib.machinery
import importlib.util
from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[2]


def load(script, name):
    """bin/<script> as a fresh module registered in sys.modules as `name` (its dataclasses look themselves up there)."""
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / script))
    module = sys.modules[name] = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(module)
    return module

import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]


def load_codeteam(exit_hours=None):
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        if exit_hours is not None:
            os.environ["CT_EXIT_HOURS"] = exit_hours
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


def test_idle_sessions_exit_after_one_hour_by_default():
    assert load_codeteam().EXIT_AFTER_H == 1.0


def test_ct_exit_hours_overrides_the_default():
    assert load_codeteam("2.5").EXIT_AFTER_H == 2.5

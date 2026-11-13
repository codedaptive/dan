"""Restart targets for the v5.5 split: runners restart, and session files also restart loops, but not buildq."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]


def load_land(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / "codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
        loader.exec_module(module)
    return module


cl = load_land("cl_v55_split")


def test_restart_targets_v55_function_file_restarts_runners():
    assert cl.restart_targets(["bin/land_v55/cmd_join.py"]) == {
        "loops": False, "runners": True, "buildq": False,
    }


def test_restart_targets_v55_session_file_restarts_loops_and_runners():
    assert cl.restart_targets(["bin/land_v55/session/session_env.py"]) == {
        "loops": True, "runners": True, "buildq": False,
    }


def test_restart_targets_v55_package_init_restarts_runners():
    assert cl.restart_targets(["bin/land_v55/__init__.py"])["runners"] is True


def test_restart_targets_similar_folder_does_not_restart():
    assert cl.restart_targets(["bin/land_v55x/a.py"]) == {
        "loops": False, "runners": False, "buildq": False,
    }


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

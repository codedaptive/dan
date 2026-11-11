"""Restart targets and independent script loads for the v5.5 split."""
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


def test_restart_targets_v55_package_init_restarts_runners():
    assert cl.restart_targets(["bin/land_v55/__init__.py"])["runners"] is True


def test_restart_targets_similar_folder_does_not_restart():
    assert cl.restart_targets(["bin/land_v55x/a.py"]) == {
        "loops": False, "runners": False, "buildq": False,
    }


def test_script_loads_keep_v55_dependencies_independent(capsys):
    cl_a = load_land("cl_a")
    cl_b = load_land("cl_b")
    team = SimpleNamespace(v55=False)
    with patch.object(cl_a, "die", side_effect=SystemExit("a")):
        with pytest.raises(SystemExit) as b_exit:
            cl_b.require_v55("join", team)
        assert b_exit.value.code == 5
        assert capsys.readouterr().err == "join needs [land] v55\n"
        with pytest.raises(SystemExit) as a_exit:
            cl_a.require_v55("join", team)
        assert a_exit.value.code == "a"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

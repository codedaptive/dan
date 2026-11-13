#!/opt/homebrew/bin/python3 -u
"""Real in-process codeteam-land loads bind independent land_v55 dependency namespaces.
No unit module is loaded; both core/LV bindings under assertion are real."""
import importlib.machinery
import importlib.util
import os
import shutil
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def seed():
    with tempfile.TemporaryDirectory(prefix="land-split-seed-", dir=ROOT) as folder:
        root = Path(folder) / "seed"
        (root / "home").mkdir(parents=True)
        yield root


@pytest.fixture(autouse=True)
def isolated_environment(seed):
    with tempfile.TemporaryDirectory(prefix="case-", dir=seed.parent) as folder:
        root = Path(folder) / "fixture"
        shutil.copytree(seed, root)
        env = {key: value for key, value in os.environ.items()
               if not key.startswith(("CODETEAM_", "HERDR_", "GIT_"))}
        env.update(HOME=str(root / "home"), GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
        with patch.dict(os.environ, env, clear=True):
            yield


def load_land(name):
    loader = importlib.machinery.SourceFileLoader(name, str(ROOT / "bin" / "codeteam-land"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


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

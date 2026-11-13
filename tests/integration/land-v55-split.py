#!/opt/homebrew/bin/python3 -u
"""v5.5 split cases that make two real loads of bin/codeteam-land, each exec'ing the script, and check that each
load's `die` and v55 dependencies are independent, so they are integration tests. The loader `load_land` is the unit
file's, loaded here."""
import importlib.machinery
import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("land_v55_split_unit", str(ROOT / "tests" / "unit" / "land-v55-split.py"))
spec = importlib.util.spec_from_loader(loader.name, loader)
unit = importlib.util.module_from_spec(spec)
loader.exec_module(unit)
load_land = unit.load_land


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

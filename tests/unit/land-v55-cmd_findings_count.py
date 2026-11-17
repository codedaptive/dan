"""Contracts for the findings-count command without the CLI parser."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_cmd_counts_unit", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def team(tmp_path):
    return SimpleNamespace(v55=True, dir=tmp_path)


def args(zone=None, until=None, json=False):
    return SimpleNamespace(zone=zone, until=until, json=json)


def test_invalid_until_exits_with_value(team, capsys):
    with pytest.raises(SystemExit):
        cl.cmd_findings_count(team, args(until="not-a-time"))
    stderr = capsys.readouterr().err
    assert "findings-count: --until" in stderr
    assert "not-a-time" in stderr


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

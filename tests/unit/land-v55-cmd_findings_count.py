"""Contracts for the findings-count command without the CLI parser."""
import importlib
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_cmd_counts_unit")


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

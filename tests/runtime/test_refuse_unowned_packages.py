import importlib.machinery
import importlib.util
import os
from pathlib import Path
import sys
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def codeteam(monkeypatch):
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
        monkeypatch.delenv("SSH_AUTH_SOCK")
    for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
        monkeypatch.delenv(name, raising=False)
    loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin/codeteam"))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_refusal_passes_team_arguments_and_reports_all_lines(codeteam, monkeypatch, tmp_path):
    team = SimpleNamespace(repo=tmp_path, base="main", lane_specs=[{"path": "docs"}])
    calls = []

    def packages(*args):
        calls.append(args)
        return ["a has no lane; its code would fall to the orc zone",
                "b has no lane; its code would fall to the orc zone"]

    monkeypatch.setattr(codeteam, "unowned_packages", packages)
    with pytest.raises(SystemExit) as error:
        codeteam.refuse_unowned_packages(team)
    assert calls == [(tmp_path, "main", [{"path": "docs"}])]
    assert "a has no lane; its code would fall to the orc zone" in str(error.value)
    assert "b has no lane; its code would fall to the orc zone" in str(error.value)


def test_no_unowned_packages_returns_none(codeteam, monkeypatch, tmp_path):
    team = SimpleNamespace(repo=tmp_path, base="main", lane_specs=[])
    monkeypatch.setattr(codeteam, "unowned_packages", lambda *args: [])
    assert codeteam.refuse_unowned_packages(team) is None

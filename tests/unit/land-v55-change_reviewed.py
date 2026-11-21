"""Post-publication review records."""
import importlib.machinery
import importlib.util
import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_change_reviewed", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def unit(tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_SESSION", "Alice")
    monkeypatch.setattr(cl, "owners", Mock(return_value=["Alice"]))
    monkeypatch.setattr(cl, "published_change", Mock(return_value={"change_id": "fullchange", "commit": "commit"}), raising=False)
    monkeypatch.setattr(cl, "now", lambda: "now")
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(team=SimpleNamespace(v55=True, dir=tmp_path, m={}, c=lambda key, default: default), args=SimpleNamespace(feature="full"))


@pytest.mark.parametrize("case, expected", [
    pytest.param("non-owner", "not a reviewer after publish", id="non-owner"),
    pytest.param("unpublished", "not a published change", id="unpublished"),
])
def test_reviewed_refuses(unit, capsys, case, expected):
    if case == "non-owner":
        cl.owners.return_value = []
    else:
        cl.published_change.return_value = None
    with pytest.raises(SystemExit):
        cl.cmd_reviewed(unit.team, unit.args)
    assert expected in capsys.readouterr().err


def test_review_appends_row(unit, capsys):
    path = unit.team.dir / "v55-reviewed.jsonl"
    path.write_text('{"time":"earlier","change_id":"other","by":"Bob"}\n')
    cl.cmd_reviewed(unit.team, unit.args)
    assert [json.loads(line) for line in path.read_text().splitlines()] == [
        {"time": "earlier", "change_id": "other", "by": "Bob"},
        {"time": "now", "change_id": "fullchange", "by": "Alice"}]
    assert capsys.readouterr().out == "fullchange: reviewed by Alice\n"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

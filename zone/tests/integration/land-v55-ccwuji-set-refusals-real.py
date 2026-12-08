"""Landing-set refusals under Wuji history that run real git: would-merge refuses a set's member before any jj
call."""
import importlib.machinery
import importlib.util
import json
import os
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

# By path: this folder's land-v55-setup does not bind FakeTeam, which the team fixture builds on.
_loader = importlib.machinery.SourceFileLoader(
    "land_v55_unit_setup", str(Path(__file__).resolve().parents[3] / "tests" / "unit" / "land-v55-setup.py"))
setup = importlib.util.module_from_spec(importlib.util.spec_from_loader(_loader.name, _loader))
_loader.exec_module(setup)
cl = setup.load_entry("cl_ccwuji_sets")
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")
WAIT = "landing sets on ccwuji come with wave B, after the switch"
MEMBERS = [{"zone": "A", "wo": "wo1"}, {"zone": "B", "wo": "wo2"}]


@pytest.fixture
def team(tmp_path, monkeypatch):
    (tmp_path / "land").mkdir()
    team = setup.FakeTeam(cl, tmp_path / "land")
    team.root = tmp_path
    team.repo = tmp_path
    team.integration = "integration"
    team.v55 = True
    team.zones = {"A": ["a"], "B": ["b"]}
    team.m = {}
    team.c = lambda key, default: default
    monkeypatch.setattr(cl.codeteam_jj, "history", Mock(return_value="ccwuji"))
    return team


def test_cmd_would_merge(team, monkeypatch, capsys):
    subprocess.run(["git", "init", "-q", str(team.repo)], check=True)
    subprocess.run(["git", "-C", str(team.repo), "-c", "user.name=Test", "-c", "user.email=test@local",
                    "commit", "--allow-empty", "-qm", "seed"], check=True)
    run = subprocess.run

    def external_command(argv, **kwargs):
        if argv[0] == cl.codeteam_jj.CCWUJI:
            return SimpleNamespace(stdout='{"ok": true}', stderr="", returncode=0)
        return run(argv, **kwargs)

    monkeypatch.setattr(subprocess, "run", external_command)
    (team.dir / cl.SETS_FILE).write_text(json.dumps({"bundle": {"members": MEMBERS}}))
    (team.root / "zwt" / "A").mkdir(parents=True)
    jj = Mock(side_effect=SystemExit(99))
    log = Mock(side_effect=SystemExit(99))
    monkeypatch.setattr(cl.codeteam_jj, "_jj", jj)
    monkeypatch.setattr(cl.codeteam_jj, "_log", log)
    exit_code = None
    try:
        cl.cmd_would_merge(team, SimpleNamespace(change="HEAD"))
    except SystemExit as exc:
        exit_code = exc.code
    assert exit_code == 2
    assert WAIT in capsys.readouterr().err
    jj.assert_not_called()
    log.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q", "-p", "no:cacheprovider"]))

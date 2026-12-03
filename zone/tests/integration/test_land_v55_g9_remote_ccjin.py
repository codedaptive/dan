"""G9 runs a ccjin team's remote validation tier without retaining receipts."""
import importlib
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")


@pytest.mark.parametrize("result", ["pass", "fail"])
def test_validate_one_remote_ccjin(monkeypatch, tmp_path, result):
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    cl = setup.land_module(monkeypatch, tmp_path, "cl_g9_remote_ccjin")
    repo = tmp_path / "repo"
    repo.mkdir()
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = {json.dumps(str(repo))}\nworktree_root = {json.dumps(str(tmp_path / "team"))}\n'
                        '[land]\nv55 = true\nroot_files = ["jin.toml"]\n')
    team = cl.Team(manifest)
    team.notify = Mock()
    tier = {"host": "remote.invalid", "path": "/validation-clone", "suite": "printf tier-suite",
            "toolchain": ["true"]}
    commit = "a" * 40
    calls = []

    def ssh(remote, command, **kwargs):
        calls.append((remote, command))
        if "~/bin/land-check " in command:
            stdout = json.dumps({"hash": commit, "result": result, "seconds": 1})
        else:
            stdout = "" if "grep " in command else "100"
        return SimpleNamespace(returncode=0, stdout=stdout, stderr="")

    monkeypatch.setattr(cl, "git", Mock(return_value=SimpleNamespace(returncode=0, stdout="", stderr="")))
    monkeypatch.setattr(cl, "ensure_land_check", Mock(return_value=None))
    monkeypatch.setattr(cl, "ssh", ssh)
    monkeypatch.setattr(cl, "spawn", Mock())
    monkeypatch.setattr(cl, "find_tool", Mock())
    monkeypatch.setattr(cl, "ccjin_validation_runs", Mock())

    assert cl.runs_ccjin(team)
    cl.validate_one(team, tier, commit)
    rows = [json.loads(line) for line in (team.dir / "validation-results.jsonl").read_text().splitlines()]
    assert len(rows) == 1
    assert rows[0]["result"] == result
    assert rows[0]["commit"] == commit
    assert "ccjin" not in rows[0]
    assert rows[0]["disk"]["free_gib"] == 100
    suite_calls = [command for remote, command in calls if remote == tier and "~/bin/land-check " in command]
    assert len(suite_calls) == 1
    assert f"~/bin/land-check {commit} 'printf tier-suite'" in suite_calls[0]
    assert "GROUP=validation CODETEAM_TEST_GROUP=validation" in suite_calls[0]
    cl.find_tool.assert_not_called()
    cl.ccjin_validation_runs.assert_not_called()
    assert cl.held_receipts(team) == {}

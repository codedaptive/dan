#!/opt/homebrew/bin/python3 -u
"""Recheck runner environment and admission through the real runner flock.

Persisted recheck/finding outcomes and worker-pool cases stay in land-v52-recheck.py;
both files share the folder's rechecking fixture and remain integration tests.
"""

import contextlib
import fcntl
import io
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest


def test_environment_hang_window(rechecking, tmp_path):
    tmp = str(tmp_path)
    with patch.dict(os.environ, {"PATH": rechecking.STUB_PATH}, clear=True):
        env = rechecking.cl.team_env(rechecking.make_team(Path(tmp)), "integration")
    assert env["CODETEAM_HANG_WINDOW"] == "600"
    assert "CODETEAM_HANG_MIN" not in env


def test_explicit_env_hang_settings_are_kept(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = SimpleNamespace(
        root=Path(tmp) / "root",
        dir=Path(tmp) / "land",
        manifest=Path(tmp) / "team.toml",
        cfg={"hang_min": 7},
        m={"env": {"CODETEAM_HANG_WINDOW": "2", "CODETEAM_HANG_CPU_PCT": "4"}},
    )
    with patch.dict(os.environ, {"CODETEAM_HANG_WINDOW": "900", "PATH": rechecking.STUB_PATH}, clear=True):
        env = rechecking.cl.team_env(team, "unit")
    assert (env["CODETEAM_HANG_WINDOW"], env["CODETEAM_HANG_CPU_PCT"]) == ("2", "4")
    team.m = {"env": {"CODETEAM_HANG_CPU_PCT": "4"}}
    with patch.dict(os.environ, {"CODETEAM_HANG_WINDOW": "900", "PATH": rechecking.STUB_PATH}, clear=True):
        env = rechecking.cl.team_env(team, "unit")
    assert (env["CODETEAM_HANG_WINDOW"], env["CODETEAM_HANG_CPU_PCT"]) == ("420", "4")


def test_recheck_runner_halted_does_not_process_pending(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    row = {"M": "pending"}
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")
    with patch.object(rechecking.cl, "halted", return_value=True), patch.object(rechecking.cl, "recheck_one") as one:
        rechecking.cl.cmd_recheck_run(team, SimpleNamespace(once=True))
    one.assert_not_called()
    assert rechecking.cl.read_recheck(team) == [row]


def test_recheck_runner_once_and_empty(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    rows = [
        {"time": "t1", "wo": "w1", "M": "first", "zones": ["A"], "overlapping": []},
        {"time": "t2", "wo": "w2", "M": "second", "zones": ["A"], "overlapping": []},
    ]
    with (
        patch.object(rechecking.cl, "halted", return_value=False),
        patch.object(rechecking.cl, "read_recheck", return_value=rows, create=True),
        patch.object(rechecking.cl, "git", return_value=SimpleNamespace(returncode=0)),
        patch.object(rechecking.cl, "recheck_one", create=True) as one,
    ):
        rechecking.cl.cmd_recheck_run(team, SimpleNamespace(once=True))
        one.assert_called_once_with(team, rows)
    with (
        patch.object(rechecking.cl, "halted", return_value=False),
        patch.object(rechecking.cl, "read_recheck", return_value=[], create=True),
        patch.object(rechecking.cl, "recheck_one", create=True) as one,
    ):
        rechecking.cl.cmd_recheck_run(team, SimpleNamespace(once=True))
        one.assert_not_called()


def test_recheck_runner_held_lock(rechecking, tmp_path):
    tmp = str(tmp_path)
    team = rechecking.make_team(Path(tmp))
    (team.dir / "recheck.jsonl").write_text('{"M":"pending"}\n')
    output = io.StringIO()
    with (team.dir / "recheck-run.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with (
            patch.object(rechecking.cl, "halted", return_value=False),
            patch.object(rechecking.cl, "recheck_one") as one,
            contextlib.redirect_stdout(output),
        ):
            try:
                result = rechecking.cl.cmd_recheck_run(team, SimpleNamespace(once=True))
            except SystemExit as exc:
                result = exc.code
            assert result in (None, 0)
            one.assert_not_called()
    assert "already running" in output.getvalue()
    assert rechecking.cl.read_recheck(team) == [{"M": "pending"}]


if __name__ == "__main__":
    selected = ["-k", " or ".join(sys.argv[1:])] if len(sys.argv) > 1 else []
    raise SystemExit(pytest.main([__file__, "-q", *selected]))

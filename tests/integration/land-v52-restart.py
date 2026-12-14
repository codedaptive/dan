#!/opt/homebrew/bin/python3 -u
"""Restart requests joined to real landing/runner locks and isolated tool/product teams.

Over 150 lines: marker arrival during a real locked runner, pending-job restart,
stage admission and ordered callbacks have distinct state sequences.
"""

import contextlib
import io
import json
import os
import plistlib
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest


def runner_label(restart, team, command):
    """The launchd label land's service_jobs gives the runner of this subcommand."""
    return next(label for label, sub, _plist, _log in restart.cl.service_jobs(team) if sub == command)


@pytest.mark.parametrize("already", [False, True], ids=["moved", "unchanged"])
def test_stage7_after_promote_only_when_base_moves(already, restart, tmp_path):
    team = restart.team_at(tmp_path)
    (team.dir / "validation-results.jsonl").write_text(
        json.dumps({"commit": restart.TIP, "result": "pass", "tests": []}) + "\n"
    )
    git, out = restart.stage7_setup(team, already=already)
    with (
        patch.object(restart.cl, "git", side_effect=git),
        patch.object(restart.cl, "out", side_effect=out),
        patch.object(restart.cl, "stamp_docs", return_value=None) as stamp,
        patch.object(restart.cl, "own_checkout", return_value=True, create=True),
        patch.object(restart.cl, "after_promote", create=True) as after,
        contextlib.redirect_stdout(io.StringIO()),
    ):
        restart.cl.stage7(team, restart.TIP)
    assert after.call_args_list == ([] if already else [((team, restart.OLD, restart.TIP), {})])
    if already:
        stamp.assert_not_called()


@pytest.mark.parametrize("changed", ["share/codeteam_hang.py", "lib/dan/buildq/slot/client.py"])
def test_after_promote_buildq_requests_restart(restart, tmp_path, changed):
    tmp = str(tmp_path)
    root = Path(tmp)
    team = restart.team_at(root)
    (team.repo / "bin" / "codeteam-buildq").write_text("import codeteam_hang\n")
    (team.repo / "share").mkdir()
    (team.repo / "share" / "codeteam_hang.py").touch()
    with (
        patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(root / "queue")}),
        patch.object(restart.cl, "HERE", team.repo / "bin"),
        patch.object(restart.cl, "out", return_value=changed + "\n"),
        patch.object(restart.cl, "restart_repo_loops") as loops,
        patch.object(restart.cl, "request_runner_restarts") as runners,
        patch.object(restart.cl.subprocess, "run") as run,
        patch.object(restart.cl.os, "kill") as kill,
        patch.object(restart.cl, "spawn") as spawn,
    ):
        restart.cl.after_promote(team, restart.OLD, restart.TIP)
    path = root / "restart" / "buildq.json"
    assert path.exists(), "build queue restart marker not written"
    data = json.loads(path.read_text())
    assert data["tip"] == restart.TIP and data["files"] == [changed] and ("waited" not in data)
    assert loops.called == runners.called == changed.startswith("lib/dan/")
    assert not run.called and (not kill.called) and (not spawn.called)


@pytest.mark.parametrize(
    "command,halted", [("recheck-run", False), ("recheck-run", True), ("validate-run", False), ("validate-run", True)]
)
def test_runner_marker_case(command, halted, restart, tmp_path):
    tmp = str(tmp_path)
    team = restart.team_at(Path(tmp))
    path = restart.marker(team, command)
    with restart.marker_probe(halted) as probe, contextlib.redirect_stdout(io.StringIO()) as log:
        getattr(restart.cl, restart.RUNNERS[command][0])(team, SimpleNamespace(once=True))
    assert not path.exists(), f"{command} did not consume marker"
    assert not probe.queue.called and not probe.recheck.called and not probe.validate.called
    probe.halt.assert_not_called()
    team.notify.assert_not_called()
    text = log.getvalue()
    label = runner_label(restart, team, command)
    assert label.endswith(f".codeteam-{restart.RUNNERS[command][1]}.sample")
    assert label in text
    assert "0123456789" in text


@pytest.mark.parametrize("command", ["recheck-run", "validate-run"])
def test_runner_no_marker_case(command, restart, tmp_path):
    tmp = str(tmp_path)
    team = restart.team_at(Path(tmp))
    with restart.active_probe() as probe:
        getattr(restart.cl, restart.RUNNERS[command][0])(team, SimpleNamespace(once=True))
    assert {"queue-run": probe.queue, "recheck-run": probe.recheck, "validate-run": probe.validate}[command].call_count == 1
    assert not team.notify.called


@pytest.mark.parametrize(
    "command,requested_ts,expected",
    [
        ("queue-run", 101, ("Stage 4", "feature")),
        ("queue-run", 99, ()),
        ("recheck-run", 101, ("Stage 5", "feature", "0123456789")),
        ("recheck-run", 99, ()),
        ("validate-run", 101, ("Stage 6", "0123456789")),
        ("validate-run", 99, ()),
    ],
)
def test_runner_waited_case(command, requested_ts, expected, restart, tmp_path):
    tmp = str(tmp_path)
    team = restart.team_at(Path(tmp))
    entry = team.dir / "queue" / "feature.json"
    entry.write_text(
        json.dumps(
            {
                "wo": "feature",
                "wos": ["feature"],
                "tip": restart.TIP,
                "base": restart.OLD,
                "zones": [],
                "review": "land",
            }
        )
    )

    job = restart.waited_job(team, command, requested_ts)
    with restart.waiting(job):
        with contextlib.redirect_stdout(io.StringIO()) as log:
            try:
                getattr(restart.cl, restart.RUNNERS[command][0])(team, SimpleNamespace(once=False))
            except restart.StopLoop:
                pass
    labels = [label for label, _sub, _plist, _log in restart.cl.service_jobs(team)]
    restarts = [line for line in log.getvalue().splitlines() if any(label in line for label in labels)]
    assert len(restarts) == 1
    label = runner_label(restart, team, command)
    assert label.endswith(f".codeteam-{restart.RUNNERS[command][1]}.sample")
    assert label in restarts[0]
    assert all(token in restarts[0] for token in expected)
    team.notify.assert_not_called()
    assert not (team.dir / "restart" / f"{command}.json").exists()


def test_restart_request_records_tip_files_without_waited(restart, tmp_path):
    tmp = str(tmp_path)
    qdir = Path(tmp) / "queue"
    restart.cl.request_buildq_restart(qdir, "0123456789abcdef", ["share/codeteam_hang.py"])
    row = json.loads((qdir.parent / "restart" / "buildq.json").read_text())
    assert row["tip"] == "0123456789abcdef" and row["files"] == ["share/codeteam_hang.py"]
    assert row["requested"] and isinstance(row["requested_ts"], (int, float))
    assert set(row) == {"requested", "requested_ts", "tip", "files"}


@pytest.mark.parametrize(
    "extra", ["none", "different-queue", "truncated"],
    ids=["single-agent", "different-queue-agent", "truncated-plist"],
)
def test_restart_at_once_with_live_stage_and_queued_job(extra, restart, tmp_path):
    root = tmp_path
    team = restart.make_team(root)
    qdir = root / "queue"
    agents = root / "agents"
    agents.mkdir()
    here = root / "checkout" / "bin"
    here.mkdir(parents=True)
    plists = [("com.bob.codeteam-jj-buildq", qdir)]
    if extra == "different-queue":
        plists.append(("com.codeteam.floor-buildq", root / "floor-queue"))
    if extra == "truncated":
        xml = plistlib.dumps({"Label": "truncated"})
        (agents / "a-truncated.plist").write_bytes(xml[:len(xml) // 2])
    for label, queue in plists:
        with (agents / f"{label}.plist").open("wb") as f:
            plistlib.dump({"Label": label, "ProgramArguments": [str(here / "codeteam-buildq")],
                           "EnvironmentVariables": {"CODETEAM_QUEUE_DIR": str(queue)}}, f)
    restart.cl.request_buildq_restart(qdir, "0123456789abcdef", [])
    p = qdir.parent / "restart" / "buildq.json"
    p.write_text(json.dumps({**json.loads(p.read_text()), "waited": []}))
    restart.holder_row(p.parent / "stages", os.getpid(), "/t.toml", ["a"], "live")
    restart.job(qdir, "t1", "queued", "1")
    kick = Mock()
    with patch.object(restart.cl, "HERE", here):
        assert restart.cl.buildq_restart_step(team, qdir=qdir, kickstart=kick, agents=agents) is True
    kick.assert_called_once_with("com.bob.codeteam-jj-buildq")
    assert not p.exists()
    team.notify.assert_called_once()
    assert team.notify.call_args.args[:2] == ("Skippy", "NOTE")
    assert all(token in team.notify.call_args.args[2] for token in ("com.bob.codeteam-jj-buildq", "main", "0123456789"))


def test_restart_failure_posts_and_releases_marker(restart, tmp_path):
    tmp = str(tmp_path)
    root = Path(tmp)
    team = restart.make_team(root)
    qdir = root / "queue"
    agents = root / "agents"
    agents.mkdir()
    here = root / "checkout" / "bin"
    here.mkdir(parents=True)
    with (agents / "buildq.plist").open("wb") as f:
        plistlib.dump({"Label": "com.bob.codeteam-jj-buildq",
                       "ProgramArguments": [str(here / "codeteam-buildq")],
                       "EnvironmentVariables": {"CODETEAM_QUEUE_DIR": str(qdir)}}, f)
    restart.cl.request_buildq_restart(qdir, "0123456789abcdef", [])
    p = qdir.parent / "restart" / "buildq.json"
    kick = Mock(side_effect=OSError("fake failure"))
    with patch.object(restart.cl, "HERE", here):
        assert restart.cl.buildq_restart_step(team, qdir=qdir, kickstart=kick, agents=agents) is True
    kick.assert_called_once_with("com.bob.codeteam-jj-buildq")
    assert not p.exists()
    assert all(
        token in team.notify.call_args.args[2] for token in ("com.bob.codeteam-jj-buildq", "0123456789", "fake failure")
    )


def test_restart_without_marker_does_nothing(restart, tmp_path):
    tmp = str(tmp_path)
    root = Path(tmp)
    team = restart.make_team(root)
    agents = root / "agents"
    agents.mkdir()
    kick = Mock()
    assert restart.cl.buildq_restart_step(team, qdir=root / "queue", kickstart=kick, agents=agents) is False
    kick.assert_not_called()
    team.notify.assert_not_called()


def test_stage2_runs_at_once_with_restart_pending(restart, tmp_path):
    tmp = str(tmp_path)
    root = Path(tmp)
    team = restart.make_team(root)
    qdir = root / "queue"
    p = restart.queue_marker(qdir)
    record = {"wo": "w", "zone": "A", "tree": str(root), "branch": "w"}
    sleep = Mock(side_effect=lambda *_: p.unlink(missing_ok=True))
    kick = Mock()
    with (
        patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(qdir)}),
        patch.object(restart.cl, "own_checkout", return_value=False),
        patch.object(restart.cl, "buildq_restart_step", kick),
        patch.object(restart.cl.time, "sleep", sleep),
        patch.object(restart.cl, "checked_members", return_value=[(record, False)]) as checked,
        patch.object(restart.cl, "out", return_value="hash"),
        patch.object(restart.cl, "merge_checked_base"),
        patch.object(restart.cl, "changed_files", return_value=[]),
        patch.object(restart.cl, "check_combined_members", return_value=(["A"], [])),
        patch.object(restart.cl, "queue_notices"),
        patch.object(
            restart.cl, "stage3_record", return_value={"wo": "w", "reviewers": {}, "seen": {}, "state": "land"}
        ),
        contextlib.redirect_stderr(io.StringIO()),
        contextlib.redirect_stdout(io.StringIO()),
    ):
        restart.cl.cmd_land(team, SimpleNamespace(wo="w", with_=[], untested=False))
    checked.assert_called_once()
    sleep.assert_not_called()
    kick.assert_not_called()
    assert p.exists()
    assert len(list((team.dir / "queue").glob("*.json"))) == 1


def test_stage5_rechecks_with_restart_pending(restart, tmp_path):
    tmp = str(tmp_path)
    root = Path(tmp)
    team = restart.make_team(root)
    qdir = root / "queue"
    restart.queue_marker(qdir)
    row = {"wo": "w", "M": "0123456789abcdef"}
    (team.dir / "recheck.jsonl").write_text(json.dumps(row) + "\n")
    with (
        patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(qdir)}),
        patch.object(restart.cl, "halted", return_value=False),
        patch.object(restart.cl, "recheck_one", return_value={}) as one,
    ):
        restart.cl.cmd_recheck_run(team, SimpleNamespace(once=True))
    one.assert_called_once()


@pytest.mark.parametrize("local", [True, False])
def test_stage6_validates_with_restart_pending(local, restart, tmp_path):
    tmp = str(tmp_path)
    root = Path(tmp)
    team = restart.make_team(root)
    qdir = root / "queue"
    restart.queue_marker(qdir)
    with (
        patch.dict(os.environ, {"CODETEAM_QUEUE_DIR": str(qdir)}),
        patch.object(restart.cl, "own_checkout", return_value=False),
        patch.object(restart.cl, "halted", return_value=False),
        patch.object(restart.cl, "stage6_target", return_value="0123456789abcdef"),
        patch.object(restart.cl, "alpha_cfg", return_value={"local": local}),
        patch.object(restart.cl, "validate_due", return_value=True),
        patch.object(
            restart.cl, "validate_one", return_value={"commit": "0123456789abcdef", "result": "fail", "tests": []}
        ) as one,
    ):
        restart.cl.cmd_validate_run(team, SimpleNamespace(once=True))
    one.assert_called_once()


def test_halted_queue_runner_drives_restart_before_halted_check(restart, tmp_path):
    tmp = str(tmp_path)
    team = restart.make_team(Path(tmp))
    events = []
    with (
        patch.object(restart.cl, "own_checkout", return_value=True),
        patch.object(restart.cl, "buildq_restart_step", side_effect=lambda *_: events.append("restart"), create=True),
        patch.object(restart.cl, "halted", side_effect=lambda *_: events.append("halted") or True),
    ):
        restart.cl.cmd_queue_run(team, SimpleNamespace(once=True))
    assert events == ["restart", "halted"], events


def test_validate_runner_drives_restart_before_own_runner_restart(restart, tmp_path):
    tmp = str(tmp_path)
    team = restart.make_team(Path(tmp))
    events = []
    with (
        patch.object(restart.cl, "own_checkout", return_value=True),
        patch.object(restart.cl, "buildq_restart_step", side_effect=lambda *_: events.append("buildq"), create=True),
        patch.object(restart.cl, "runner_restart", side_effect=lambda *_: events.append("runner") or True),
    ):
        restart.cl.cmd_validate_run(team, SimpleNamespace(once=True))
    assert events == ["buildq", "runner"], events


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

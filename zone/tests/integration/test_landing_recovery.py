# codechi:test zit
"""Retries leave enough durable state to finish the recorded operation."""
import json
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.findings.store import change_finding
from dan.landing.land_files import LANDING_FILE, OWED_FILE
from dan.landing.positions import guard
from dan.landing.publication.followups import close_published_fixes, commit_header
from dan.landing.publication.rows import published_row
from dan.landing.review.publications import published_rows
from dan.model.process import Result
from dan.landing.landing.steps import step_results
from dan.paths.env_name import env_name
from dan.paths.landing import PUBLISHED_FILE
from dan.landing.recheck import advance, results, runner
from dan.landing.review import conflicts
from dan.landing.validation import checkout, promotion, services
from dan.landing.validation import runner as validation
from dan.testing.validation import validation_inputs
from tests.unit.landing_cases import landing_case  # noqa: F401


@pytest.fixture
def team():
    return SimpleNamespace(dir=Path("/checkout"), repo=Path("/checkout"), m={}, v55=False,
                           manifest=Path("demo.toml"), integration="integration", landing="landing",
                           c=lambda key, default: default)


def test_replay_uses_recorded_commit_and_retains_failed_intent(monkeypatch, team):
    ports = validation_inputs()
    path = team.dir / "promote.json"
    intent = {"C": "saved", "old_integration": "before"}
    ports.files.write_text(path, json.dumps(intent))
    finish = Mock(side_effect=[promotion.PromotionRefused("branch moved"), None])
    monkeypatch.setattr(promotion, "finish_promotion", finish)
    with pytest.raises(promotion.PromotionRefused, match="branch moved"):
        promotion.stage7(ports, team, "other")
    assert json.loads(ports.files.read_text(path)) == intent
    assert promotion.stage7(ports, team, "other") == "saved"
    assert [call.args[2] for call in finish.call_args_list] == [intent, intent]
    assert not ports.files.exists(path)


def test_dirty_checkout_reports_owed_restarts(monkeypatch, team):
    ports = validation_inputs()
    note, move = Mock(), Mock()
    monkeypatch.setattr(checkout, "uncommitted", Mock(return_value=" M changed.py"))
    monkeypatch.setattr(checkout, "lfs_pointer_kept", Mock(return_value=None))
    monkeypatch.setattr(checkout, "_owed_restarts", Mock(return_value=(True, [], None)))
    monkeypatch.setattr(checkout, "promote_note", note)
    monkeypatch.setattr(checkout, "_move_live_checkout_error", move)
    checkout.move_live_checkout(ports, team, "old", "new")
    move.assert_not_called()
    assert all(word in note.call_args.args[-1] for word in
               ("changed.py", "codeteam2 loops", "landing runners", "build queue", "checkout --detach main"))


@pytest.mark.parametrize("started, waited", [(1, "after its job ended: set A"), (2, "no job running"), (3, "no job running")])
def test_restart_consumed_once_at_job_boundary(team, started, waited, capsys):
    ports = validation_inputs()
    path = team.dir / "restart" / "queue-run.json"
    ports.files.ensure_folder(path.parent)
    ports.files.write_text(path, json.dumps({"tip": "abc", "requested_ts": 2}))
    assert services.runner_restart(ports, team, "queue-run", (started, lambda: "set A"))
    assert waited in capsys.readouterr().out
    assert not services.runner_restart(ports, team, "queue-run")


def test_poll_only_when_queue_exhausted(team, monkeypatch):
    ports = validation_inputs(line_buffered_stdout=Mock())
    team.c = lambda key, default: 5
    monkeypatch.setattr(advance, "drive_buildq_restart", Mock())
    monkeypatch.setattr(advance, "runner_restart", lambda *_: ports.clock.now() > 0)
    monkeypatch.setattr(advance, "queue_idle_poll", Mock(return_value=None))
    monkeypatch.setattr(advance, "queue_maintenance", Mock(return_value=(0, 0)))
    def take_one(*args, **kwargs):
        ports.line_buffered_stdout.assert_called_once_with()
        return take.call_count < 3

    take = Mock(side_effect=take_one)
    monkeypatch.setattr(advance, "advance_queue", take)
    advance.cmd_queue_run(team, SimpleNamespace(once=False), ports=ports)
    assert take.call_count == 3 and ports.clock.now() == 5
    ports.line_buffered_stdout.assert_called_once_with()


@pytest.mark.parametrize("starter, source", [
    pytest.param("advance_queue", "ting-queue-run", id="queue-pass"),
    pytest.param("queue_maintenance", None, id="queue-run-sweep"),
    pytest.param(None, None, id="other-verb"),
])
def test_slot_call_job_source(team, monkeypatch, starter, source):
    ports = validation_inputs(line_buffered_stdout=Mock())
    envs = []
    ports.proc.programs["/bin/sh"] = lambda call: (envs.append(call.env) or 0, Result(0, b"ok\n"))
    ports.environment = lambda: {"PATH": "/usr/bin"}
    kept_out = {env_name(key) for key in ("CODETEAM_SESSION", "CODETEAM_ZONE")} | {"CODETEAM_SESSION", "CODETEAM_ZONE"}
    for key in kept_out:
        monkeypatch.delenv(key, raising=False)
    start = partial(step_results, ports, "/tree", [("tests app", "zone-tool job submit -- true")])
    monkeypatch.setattr(advance, "drive_buildq_restart", Mock())
    monkeypatch.setattr(advance, "runner_restart", lambda *_: False)
    monkeypatch.setattr(advance, "queue_idle_poll", Mock(return_value=None))
    monkeypatch.setattr(advance, "queue_maintenance",
                        lambda *a, **k: (starter == "queue_maintenance" and start({"PATH": "/usr/bin"}), (0, 0))[1])
    monkeypatch.setattr(advance, "advance_queue",
                        lambda *a, **k: bool(start({"PATH": "/usr/bin"})) if starter == "advance_queue" else False)
    if starter is None:
        start({"PATH": "/usr/bin"})
    else:
        advance.cmd_queue_run(team, SimpleNamespace(once=True), ports=ports)
    [env] = envs
    assert env.get(env_name("CODETEAM_JOB_SOURCE")) == source
    assert not kept_out & set(env)


@pytest.mark.parametrize("command", ["recheck", "validate"])
def test_runner_line_buffers_before_first_lock(team, command, monkeypatch):
    ports = validation_inputs(line_buffered_stdout=Mock())

    def busy(*args, **kwargs):
        ports.line_buffered_stdout.assert_called_once_with()
        return None

    monkeypatch.setattr(ports.files, "lock", busy)
    if command == "recheck":
        runner.cmd_recheck_run(team, None, ports=ports)
    else:
        validation.cmd_validate_run(ports, team, None)


def test_accept_records_publications_before_releasing_stop(monkeypatch, team):
    team.v55 = True
    ports = validation_inputs(output=Mock())
    path, stopped = team.dir / guard.POSITIONS_FILE, team.dir / guard.STOPPED_FILE
    old, new = {"main": "old"}, {"main": "tip"}
    ports.files.write_text(path, json.dumps({"refs": old}))
    ports.files.write_text(stopped, "hold")

    def publish(p, t, before, after):
        assert (before, after) == (old, new)
        assert p.files.exists(stopped) and json.loads(p.files.read_text(path))["refs"] == old

    monkeypatch.setattr(guard, "current_positions", Mock(return_value=new))
    accepted = Mock(side_effect=publish)
    monkeypatch.setattr(guard, "accepted_publications", accepted)
    guard.cmd_accept_positions(ports, team, None)
    accepted.assert_called_once()
    assert json.loads(ports.files.read_text(path))["refs"] == new
    assert not ports.files.exists(stopped)
    ports.output.assert_called_once_with("main tip")


@pytest.mark.parametrize("shape,published,closes,runs", [
    pytest.param("single", ["A"], True, 1, id="single-published-closes"),
    pytest.param("batch", ["A"], False, 1, id="batch-unpublished-member-kept"),
    pytest.param("batch", ["A", "B"], True, 2, id="batch-all-published-closed-then-noop"),
    pytest.param("none", [], False, 2, id="no-landing-file-twice"),
])
def test_accept_positions_closes_published_landing(landing_case, monkeypatch, shape, published, closes, runs):
    ports, team = landing_case
    ports.output = print
    refs = {"refs/heads/main": "hand-pushed", "refs/heads/integration": "integration-tip"}
    team.save_record(team.dir / guard.POSITIONS_FILE, {"refs": refs})
    monkeypatch.setattr(guard, "current_positions", lambda *_: refs)
    a = {"change_id": "A", "zone": "app", "commit": "squash-a", "position": "land-a", "changed": ["app/a.py"]}
    b = {"change_id": "B", "zone": "other", "commit": "squash-b", "position": "land-b", "changed": ["other/b.py"]}
    waiting = team.dir / LANDING_FILE
    if shape != "none":
        record = a if shape == "single" else {
            "batch": [a, b], "base": "base-tip", "position": "batch-tip", "time": "t", "g7": {"step": "verdict"},
        }
        team.save_record(waiting, {**record, "g7_placeless": ["test runner crashed"]})
        original = ports.files.read_text(waiting)
    ports.files.write_text(team.dir / PUBLISHED_FILE, "".join(
        json.dumps({"change_id": change, "zone": "app", "commit": "hand-pushed", "landed": "hand-pushed"}) + "\n"
        for change in published
    ))
    finding = team.dir / "findings" / "A.json"
    for _ in range(runs):
        guard.cmd_accept_positions(ports, team, None)
        if shape == "batch" and not closes:
            assert ports.files.read_text(waiting) == original
        else:
            assert not ports.files.exists(waiting)
        assert not ports.files.exists(team.dir / OWED_FILE)
        if closes:
            rows = json.loads(ports.files.read_text(finding))
            assert [(row["by"], row["zone"], row["where"], row["what"]) for row in rows] == [
                ("G7", "orc", "G7", "test runner crashed")
            ]
            assert len(team.notifications) == 1
            assert team.notifications[0][0:2] == ("orc", "REQUEST")
        else:
            assert not ports.files.exists(finding)
            assert team.notifications == []


@pytest.mark.parametrize("kind", [
    pytest.param("squash", id="squash"),
    pytest.param("docs-seat", id="docs-seat"),
    pytest.param("hotfix", id="hotfix"),
])
def test_accept_positions_queues_docs_job(landing_case, kind):
    ports, team = landing_case
    sha = "1234567890abcdef1234567890abcdef12345678"
    old = "abcdef1234567890abcdef1234567890abcdef12"
    target = "fedcba0987654321fedcba0987654321fedcba09"
    message = "hand hotfix" if kind == "hotfix" else (
        "squash\nWuji-Change-Id: change-1\nWuji-Zone: app\nWuji-Squash-Of: source-tip"
    )
    team.zones = {"app": ["app"]}
    team.save_record(team.dir / guard.POSITIONS_FILE, {"refs": {"refs/heads/main": old}})
    if kind == "docs-seat":
        ports.files.ensure_folder(team.dir / "approvals")
        team.save_record(
            team.dir / "approvals" / f"{sha}.json", {"commit_id": sha, "zone": "docs:docs-follow-1", "how": "docs-seat"}
        )
    ports.git_history.init(str(team.repo))
    ports.published_row = partial(published_row, ports)
    ports.close_published_fixes = partial(close_published_fixes, ports)
    ports.commit_header = partial(commit_header, ports)
    ports.session = "reviewer"
    ports.zone_coordinator = lambda team, zone: zone
    ports.output = Mock()
    ports.error = Mock()
    queue = Mock()
    ports.docs_queue = lambda: queue

    def git(invocation):
        args = invocation.argv
        if "rev-parse" in args:
            output = target if args[-1] == "refs/heads/main" else old
        elif "rev-list" in args:
            output = sha
        elif "diff-tree" in args and args[-1] == sha:
            output = "app/alpha.py\napp/zeta.py"
        elif "log" in args and "-1" in args:
            output = f"{old}\n{message}"
        elif "--format=%B%x00" in args:
            output = "Request: zeta\x00Wuji-Request: rwt-alpha\x00Request: zeta"
        elif "--format=%s" in args:
            output = "implement feature"
        else:
            output = ""
        return 0, Result(0, (output + "\n").encode())

    ports.proc.programs["git"] = git
    ports.history_git = lambda args, folder: ports.proc.capture(["git", *args], cwd=str(folder))
    guard.cmd_accept_positions(ports, team, None)
    if kind == "docs-seat":
        queue.append_docs_job.assert_not_called()
    elif kind == "squash":
        queue.append_docs_job.assert_called_once_with(
            team.root, "change-1", sha, ["alpha", "zeta"], ["app/alpha.py", "app/zeta.py"]
        )
    else:
        queue.append_docs_job.assert_called_once_with(team.root, sha, sha, [], ["app/alpha.py", "app/zeta.py"])


@pytest.mark.parametrize("changed,owner", [
    pytest.param(["app/a.py", "app/b.py"], "app", id="one-zone"),
    pytest.param(["app/a.py", "other/b.py"], "orc", id="two-zones"),
    pytest.param(["unowned/c.py"], "orc", id="unowned"),
])
def test_accept_positions_records_hotfix(landing_case, changed, owner):
    ports, team = landing_case
    sha = "1234567890abcdef1234567890abcdef12345678"
    old = "abcdef1234567890abcdef1234567890abcdef12"
    later = "fedcba0987654321fedcba0987654321fedcba09"
    team.zones = {"app": ["app"], "other": ["other"]}
    team.save_record(team.dir / guard.POSITIONS_FILE, {"refs": {"refs/heads/main": old}})
    ports.git_history.init(str(team.repo))
    ports.published_row = partial(published_row, ports)
    ports.close_published_fixes = partial(close_published_fixes, ports)
    ports.commit_header = lambda folder, rev: ([old], ["hand hotfix"])
    ports.session = "reviewer"
    ports.zone_coordinator = lambda team, zone: zone
    ports.output = Mock()
    ports.error = Mock()
    queue = Mock()
    ports.docs_queue = lambda: queue

    def git(invocation):
        args = invocation.argv
        if "rev-parse" in args:
            output = later if args[-1] == "refs/heads/main" else old
        elif "rev-list" in args:
            output = sha
        elif "diff-tree" in args or "diff" in args:
            output = "\n".join(changed)
        elif "log" in args and "-1" in args:
            output = f"{old}\nhand hotfix\n"
        else:
            output = ""
        return 0, Result(0, (output + "\n").encode())

    ports.proc.programs["git"] = git
    ports.history_git = lambda args, folder: ports.proc.capture(["git", *args], cwd=str(folder))
    guard.cmd_accept_positions(ports, team, None)
    rows = published_rows(ports, team)
    assert [(row["change_id"], row["commit"], row["zone"]) for row in rows] == [(sha, later, owner)]
    queue.append_docs_job.assert_called_once_with(team.root, sha, sha, [], changed)
    team.save_record(team.dir / guard.POSITIONS_FILE, {"refs": {"refs/heads/main": old}})
    guard.cmd_accept_positions(ports, team, None)
    assert published_rows(ports, team) == rows
    queue.append_docs_job.assert_called_once_with(team.root, sha, sha, [], changed)
    change_finding(ports, team, SimpleNamespace(
        feature=sha, wo=None, same_as=None, zone=owner, where="app/a.py:1", severity=2,
        kind="other", what="a finding", belongs=None,
    ))
    assert json.loads(ports.files.read_text(team.dir / "findings" / f"{sha}.json"))[0]["id"] == f"{sha}#1"
    assert ports.output.call_args.args == (f"{sha}#1",)


def test_stage7_refuses_inner_commit_even_with_passing_tests(team, monkeypatch):
    ports = validation_inputs()
    rows = [{"commit": c, "result": "pass", "tests": [{"name": "suite", "result": "pass"}],
             "time": "2026-11-12T15:00:00-06:00"} for c in ("previous", "inner")]
    for name, value in dict(set_inner_commits={"inner"}, validation_rows=rows,
                            ancestry=lambda *_: True, all_findings=[], landed_hashes={}).items():
        monkeypatch.setattr(promotion, name, Mock(return_value=value))
    assert promotion.promotion_target(ports, team) == "previous"
    with pytest.raises(promotion.PromotionRefused, match="inside a --with set"):
        promotion.check_promotion(ports, team, "inner")


@pytest.mark.parametrize("present", [True, False])
def test_itest_retries_only_the_affected_tree(team, monkeypatch, present):
    ports = validation_inputs(exclude=Mock())
    tree = team.dir / "itest"
    if present:
        ports.files.ensure_folder(tree)
    git = Mock(side_effect=[SimpleNamespace(returncode=1, stderr="already registered worktree"),
                            SimpleNamespace(returncode=0)])
    monkeypatch.setattr(results, "git", git)
    assert results.itest_checkout(team, "tip", ports=ports) == tree
    first, retry = [call.args[1:] for call in git.call_args_list]
    assert "-f" not in first and "-f" in retry
    assert tuple(arg for arg in retry if arg != "-f") == first
    assert first[:2] == ((tree, "checkout") if present else (team.repo, "worktree"))
    assert ports.exclude.call_count == int(not present)


def test_unrelated_checkout_failure_is_not_retried(team, monkeypatch):
    git = Mock(return_value=SimpleNamespace(returncode=1, stderr="unknown commit"))
    monkeypatch.setattr(results, "git", git)
    with pytest.raises(results.CheckoutFailed, match="unknown commit"):
        results.itest_checkout(team, "tip", ports=validation_inputs())
    git.assert_called_once()


def test_builds_skip_only_comment_changes(team, monkeypatch):
    ports = validation_inputs(merged_landing=Mock(return_value=False))
    rows = [{"hash": kind, "wos": [kind], "range": "base..tip", "no_build": kind + ": reason"}
            for kind in ("code", "comment-only", "docs-only")]
    ports.files.write_text(team.dir / "landed.log", "".join(json.dumps(row) + "\n" for row in rows))
    monkeypatch.setattr(conflicts, "git", Mock(return_value=SimpleNamespace(returncode=0)))
    monkeypatch.setattr(conflicts, "out", Mock(return_value="src/a"))
    for builds, expected in [(False, ["code", "comment-only", "docs-only"]), (True, ["code", "docs-only"])]:
        assert conflicts.intervening_landings(team, "base", "tip", builds, ports=ports) == [(w, ["src/a"]) for w in expected]

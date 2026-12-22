# codechi:test zit
"""Retries leave enough durable state to finish the recorded operation."""
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.landing.land_files import LANDING_FILE, OWED_FILE
from dan.landing.positions import guard
from dan.paths.landing import PUBLISHED_FILE
from dan.landing.recheck import advance, results, runner
from dan.landing.review import conflicts
from dan.landing.validation import checkout, migrate, promotion, services, target
from dan.landing.validation import runner as validation
from dan.testing.validation import validation_inputs


@pytest.fixture
def team():
    return SimpleNamespace(dir=Path("/checkout"), repo=Path("/checkout"), m={}, v55=False,
                           manifest=Path("demo.toml"), integration="integration", landing="landing")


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


def test_migration_checks_effects_before_checkpoint(monkeypatch, team):
    ports = validation_inputs(env={}, land_tool_env="LAND")
    path = team.dir / "move.json"
    record = {"old_integration": "old", "base": "base", "done": []}
    git = Mock(return_value=SimpleNamespace(returncode=0, stdout="old\n"))
    monkeypatch.setattr(migrate, "git", git)
    monkeypatch.setattr(migrate, "out", Mock(return_value="base"))
    monkeypatch.setattr(migrate, "cmd_install_hook", Mock(side_effect=[OSError("fault"), None]))
    monkeypatch.setattr(migrate, "read_recheck", Mock(return_value=[{"move": True}]))
    backlog = Mock()
    monkeypatch.setattr(migrate, "move_backlog", backlog)
    with pytest.raises(OSError, match="fault"):
        migrate.migrate_v54_steps(ports, team, path, record)
    saved = json.loads(ports.files.read_text(path))
    assert saved["done"] == ["landing"]
    migrate.migrate_v54_steps(ports, team, path, saved)
    assert json.loads(ports.files.read_text(path))["done"] == ["landing", "hook", "integration", "recheck", "backlog"]
    assert all("update-ref" not in call.args for call in git.call_args_list)
    assert not ports.files.exists(team.dir / "recheck.jsonl")
    backlog.assert_called_once_with(ports, team, "base", "old")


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


def test_stage6_waits_for_entire_set(team, monkeypatch):
    ports = validation_inputs()
    monkeypatch.setattr(target, "move_tip", Mock(return_value=None))
    monkeypatch.setattr(target, "read_recheck", Mock(return_value=[{"M": "last"}]))
    monkeypatch.setattr(target, "out", Mock(return_value="latest\nlast\ninner\nfirst\nprevious"))
    monkeypatch.setattr(target, "set_inner_commits", Mock(return_value={"first", "inner"}))
    monkeypatch.setattr(target, "ancestry", Mock(return_value=lambda a, b: b in ("last", "latest")))
    assert target.stage6_target(ports, team) == "previous"


def test_stage7_refuses_inner_commit_even_with_passing_tests(team, monkeypatch):
    ports = validation_inputs()
    rows = [{"commit": c, "result": "pass", "tests": [{"name": "suite", "result": "pass"}],
             "time": "2026-11-12T15:00:00-06:00"} for c in ("previous", "inner")]
    for name, value in dict(move_tip=None, set_inner_commits={"inner"}, validation_rows=rows,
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


def test_move_preserves_old_integration_and_enqueues_one_recheck(monkeypatch, team):
    ports = validation_inputs(env={}, land_tool_env="LAND")
    team.zones = {"B": ["B"], "C": ["C"], "A": ["A"]}
    path = team.dir / "v54-move.json"
    record = {"old_integration": "old", "base": "base", "done": []}
    refs = {"refs/heads/integration": "old"}

    def git(p, repo, cmd, *args, **flags):
        if cmd == "rev-parse":
            value = refs.get(args[-1])
            return SimpleNamespace(returncode=int(value is None), stdout=value)
        ref, new, previous = args
        assert cmd == "update-ref" and flags["env"]["LAND"] == "1" and refs.get(ref, "") == previous
        refs[ref] = new

    def out(p, repo, cmd, *args):
        assert cmd == "rev-parse"
        if args == ("integration",):
            return refs["refs/heads/integration"]
        assert args == ("--path-format=absolute", "--git-common-dir")
        return str(team.dir)

    monkeypatch.setattr(migrate, "git", git)
    monkeypatch.setattr(migrate, "out", out)
    for job in ("cmd_install_hook", "record_positions", "move_backlog"):
        monkeypatch.setattr(migrate, job, Mock())
    for _ in range(2):
        migrate.migrate_v54_steps(ports, team, path, record)
        record = json.loads(ports.files.read_text(path))
    assert refs == {"refs/heads/integration": "base", "refs/heads/landing": "old"}
    assert record["done"] == ["landing", "hook", "integration", "recheck", "backlog"]
    assert not ports.files.exists(team.dir / "codeteam-adopt")
    row = json.loads(ports.files.read_text(team.dir / "recheck.jsonl"))
    assert row == dict(M="old", wo="v54-move", overlapping=[], zones=["A", "B", "C"], move=True, time=row["time"])


def test_move_requests_only_changed_zones_once(monkeypatch, team):
    ports = validation_inputs()
    ports.files.ensure_folder(team.dir / "reviews")
    team.zones = {"A": ["A"], "B": ["B"], "C": ["C"]}
    team.notify, team.c = Mock(), team.m.get
    monkeypatch.setattr(migrate, "out", Mock(return_value="A/x\nB/y"))
    for _ in range(2):
        migrate.move_backlog(ports, team, "base", "old")
    [notice] = team.notify.call_args_list
    recipient, kind, text = notice.args
    assert (recipient, kind) == ("Kong", "REQUEST")
    assert not ports.files.exists(team.dir / "reviews/backlog-C.json")
    for zone in "AB":
        row = json.loads(ports.files.read_text(team.dir / f"reviews/backlog-{zone}.json"))
        assert row["requested"] and row == {"from": "base", "to": "old", "zone": zone,
                                             "state": "pending", "requested": row["requested"]}
        assert all(s in text for s in (f"base..old -- {zone}", f"v54-backlog-{zone}", f"reviewed backlog-{zone}"))

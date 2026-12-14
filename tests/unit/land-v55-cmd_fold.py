"""Contracts for folding Kong's request into a zone squash."""
import contextlib
import inspect
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")
cl = setup.load_entry("cl_cmd_fold_unit")


@pytest.mark.parametrize("case, statuses, exit_code, named", [
    pytest.param("joined", ["joined"], 0, None, id="joined"),
    pytest.param("base", ["joined"], 0, None, id="join-base"),
    pytest.param("base-no-keyword", ["joined"], 0, None, id="join-without-base-keyword"),
    pytest.param("older", ["joined"], 0, None, id="older-than-standing-approval"),
    pytest.param("moved", ["moved", "joined"], 0, None, id="moved-then-joined"),
    pytest.param("unknown", [], 5, None, id="unknown-zone"),
    pytest.param("held", [], 3, None, id="landing-hold"),
    pytest.param("open", ["joined"], 0, None, id="other-request-open"),
    pytest.param("missing", [], 5, None, id="missing-fix"),
    pytest.param("dirty", [], 5, "fix-123456789abc", id="unsaved-fix"),
    pytest.param("conflict", ["conflicted"], 2, None, id="conflicted-join"),
    pytest.param("warning", ["joined"], 4, None, id="joined-with-warning"),
    pytest.param("not-joined", ["not-joined"], 1, None, id="not-joined"),
    pytest.param("paused-join", [], 2, None, id="paused-join"),
    pytest.param("paused-fold", ["joined"], 2, None, id="paused-fold"),
])
def test_cmd_fold(monkeypatch, tmp_path, capsys, case, statuses, exit_code, named):
    team = SimpleNamespace(repo=tmp_path / "repo", root=tmp_path, dir=tmp_path, m={}, zones=["app"], v55=True,
                           notify=Mock(), c=lambda key, default: default,
                           wo_file=lambda wo: tmp_path / f"{wo}.json")
    if case == "joined":
        (team.dir / cl.FIXES_FILE).write_text(json.dumps({"commit/old-commit": ["f#1"]}))
    if case in ("base", "base-no-keyword"):
        (tmp_path / "fix-123456789abc.json").write_text('{"base": "cut-base"}')
    folder = tmp_path / "fix-123456789abc"
    listing = "" if case == "missing" else f"worktree {folder}\nbranch refs/heads/req/app/fix-123456789abc\n\n"
    if case == "open":
        listing += f"worktree {tmp_path / 'other-work'}\nbranch refs/heads/req/app/other-work\n\n"
    events = Mock()
    lock_state = {"held": False, "entries": 0, "listings": []}

    @contextlib.contextmanager
    def zit_lock(*args, **kwargs):
        lock_state["entries"] += 1
        lock_state["held"] = True
        try:
            yield
        finally:
            lock_state["held"] = False

    def git(cwd, *args, **kwargs):
        if "worktree" in args:
            lock_state["listings"].append(lock_state["held"])
            return SimpleNamespace(stdout=listing, returncode=0)
        return SimpleNamespace(stdout=" M changed.txt\n" if case == "dirty" else "", returncode=0)

    jj = SimpleNamespace(
        JjError=cl.codeteam_jj.JjError,
        join=Mock(side_effect=[SimpleNamespace(status=s, conflicts={}, warning="zone folder sync failed" if case == "warning" else None) for s in statuses]),
        fold_fix=Mock(return_value=(SimpleNamespace(change_id="squash-change", commit_id="new-commit", conflicted=False), None)),
        remove_folder=Mock(),
        codeteam_ccwuji=Mock(return_value={"outcome": "paused", "paused": {"commit": "e95b43d1", "onto": "3a90a7ff", "files": ["shared.txt"]}}),
        zit_lock=Mock(side_effect=zit_lock),
        _git=Mock(side_effect=lambda args, *a, **kw: SimpleNamespace(stdout=(
            listing if "worktree" in args else " M changed.txt\n" if case == "dirty" else ""), returncode=0)),
    )
    if case == "base":
        def takes_base(repo, folder, request, zone, *, lock=None, base=None):
            pass

        jj.join = Mock(side_effect=[SimpleNamespace(status="joined", conflicts={}, warning=None)])
        jj.join.__signature__ = inspect.signature(takes_base)
    if case == "base-no-keyword":
        def no_base(repo, folder, request, zone, *, lock=None):
            pass

        jj.join = Mock(side_effect=[SimpleNamespace(status="joined", conflicts={}, warning=None)])
        jj.join.__signature__ = inspect.signature(no_base)
    if case.startswith("paused-"):
        err = jj.JjError("refused")
        err.answer = {"verb": "join" if case == "paused-join" else "squash", "ok": False,
                      "outcome": "zone-paused", "exit": 3,
                      "lines": ["zone b is paused in /x/zwt/b: after-publish left its replay onto origin conflicted",
                                "nothing was squashed and no ref moved"],
                      "owner": "the zone's coordinator", "paused_folder": "/x/zwt/b"}
        (jj.join if case == "paused-join" else jj.fold_fix).side_effect = err
    events.attach_mock(jj.join, "join")
    events.attach_mock(jj.fold_fix, "fold_fix")
    events.attach_mock(jj.remove_folder, "remove_folder")
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "require_v55", Mock())
    monkeypatch.setattr(cl, "v55_zones", Mock(return_value=["app"]))
    monkeypatch.setattr(cl, "held_zones", Mock(return_value={"app"} if case == "held" else set()))
    monkeypatch.setattr(cl, "landing_hold_lock", lambda *a, **kw: contextlib.nullcontext())
    monkeypatch.setattr(cl, "git", Mock(side_effect=git))
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"commit_id": "approved-commit"} if case == "older" else None))
    monkeypatch.setattr(cl, "standing_approval", Mock(return_value=None), raising=False)
    monkeypatch.setattr(cl, "kept_approval", Mock(return_value=("re-record", "reviewed")))
    monkeypatch.setattr(cl, "rerecord_if_approved", Mock())
    monkeypatch.setattr(cl, "save_kept_approval", Mock())
    monkeypatch.setattr(cl, "zone_squash_commit", Mock(return_value="old-commit"))
    args = SimpleNamespace(zone="unknown" if case == "unknown" else "app", fix="fix-123456789abc")
    exit_actual = None
    try:
        cl.cmd_fold(team, args)
    except SystemExit as exc:
        exit_actual = exc.code
    output = capsys.readouterr()
    if case == "joined":
        assert json.loads((team.dir / cl.FIXES_FILE).read_text())["commit/new-commit"] == ["f#1"]
    if case.startswith("paused-"):
        assert exit_actual == 2
        assert "/x/zwt/b" in output.out.splitlines()[0]
        assert "  shared.txt" in output.out.splitlines()
        return
    if named:
        assert named in output.err
    if case == "dirty":
        assert str(folder) in output.err
    if case == "open":
        assert lock_state["listings"] == [True]
    if case == "older":
        cl.kept_approval.assert_not_called()
        cl.rerecord_if_approved.assert_not_called()
        cl.save_kept_approval.assert_not_called()
        assert [c.args[:2] for c in team.notify.call_args_list] == [("Kong", "REQUEST")]
        assert "approved-commit" in output.out
    else:
        team.notify.assert_not_called()
    if case == "base":
        assert jj.join.call_args.kwargs["base"] == "cut-base"
    if case == "base-no-keyword":
        assert "base" not in jj.join.call_args.kwargs
    if case in ("joined", "base", "base-no-keyword", "moved", "warning", "open", "older"):
        assert "squash-change" in output.out
        assert "new-commit" in output.out
        assert [event[0] for event in events.mock_calls] == ["join"] * len(statuses) + ["fold_fix", "remove_folder"]
        assert lock_state["entries"] == 1
        for item in jj.join.call_args_list:
            assert item.args[0] == team.repo
            assert Path(item.args[1]) == folder
            assert item.args[2:4] == ("fix-123456789abc", "zone/app")
            assert "lock" in item.kwargs
        assert jj.fold_fix.call_args.args[:3] == (team.repo, "zone/app", "fix-123456789abc")
        assert "lock" in jj.fold_fix.call_args.kwargs
        jj.remove_folder.assert_called_once_with(team.repo, "fix-123456789abc")
        if case == "warning":
            assert len(output.err.splitlines()) == 1
            assert "zone folder sync failed" in output.err
    else:
        assert jj.join.call_count == (1 if case in ("conflict", "not-joined") else 0)
        if case == "not-joined":
            assert output.out.startswith("fold app --fix fix-123456789abc: not-joined ")
            assert "resolve" not in output.out + output.err
        jj.fold_fix.assert_not_called()
        jj.remove_folder.assert_not_called()
    assert exit_actual == (exit_code or None)


@pytest.mark.parametrize("argv, valid", [
    pytest.param(["fold", "app", "--fix", "fix-123456789abc"], True, id="with-fix"),
    pytest.param(["fold", "app"], False, id="fix-required"),
])
def test_fold_parser(monkeypatch, capsys, argv, valid):
    team, dispatch = object(), Mock()
    monkeypatch.setattr(cl, "Team", Mock(return_value=team))
    monkeypatch.setattr(cl, "cmd_fold", dispatch, raising=False)
    if not valid:
        with pytest.raises(SystemExit) as exc:
            cl.main(["manifest.toml", *argv])
        assert exc.value.code == 2
        assert "--fix" in capsys.readouterr().err
        dispatch.assert_not_called()
        return
    cl.main(["manifest.toml", *argv])
    dispatch.assert_called_once()
    received_team, args = dispatch.call_args.args
    assert received_team is team
    assert (args.cmd, args.zone, args.fix) == ("fold", "app", "fix-123456789abc")

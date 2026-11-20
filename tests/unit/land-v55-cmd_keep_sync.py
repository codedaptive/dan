"""Unit contract for fast-forwarding an explicitly kept branch."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader(
    "cl_keep_sync", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)

OLD = "1111111111111111111111111111111111111111"
NEW = "2222222222222222222222222222222222222222"


@pytest.fixture
def unit(monkeypatch, tmp_path):
    state = SimpleNamespace(invalid=False, checked_out=False, missing=False,
                            symbolic=False, same=False, diverged=False, fetch_fails=False, events=[])
    team = SimpleNamespace(v55=True, repo=tmp_path / "repo", dir=tmp_path,
                           m={"base": "develop", "branch_keep": ["release", "integration"]},
                           landing="landing", integration="integration", lab=False,
                           c=lambda key, default: default)

    def git(cwd, *args, check=True, **kwargs):
        state.events.append(("git", *args))
        rc, output = 0, ""
        if args[:2] == ("check-ref-format", "--branch"):
            rc = int(state.invalid)
        elif args[:3] == ("worktree", "list", "--porcelain"):
            output = "worktree /scratch/other\nbranch refs/heads/release\n" if state.checked_out else ""
        elif args[:2] == ("symbolic-ref", "-q"):
            rc = int(not state.symbolic)
            output = "refs/heads/develop" if state.symbolic else ""
        elif args[0] == "fetch":
            rc = int(state.fetch_fails)
        elif args[0] == "rev-parse":
            if any("refs/remotes/origin/" in arg for arg in args):
                output = OLD if state.same else NEW
            else:
                rc = int(state.missing)
                output = "" if state.missing else OLD
        elif args[:2] == ("merge-base", "--is-ancestor"):
            rc = int(state.diverged)
        if rc and check:
            cl.die("git failed", 1)
        return SimpleNamespace(stdout=output + ("\n" if output else ""), stderr="", returncode=rc)

    class Lock:
        def __init__(self, team):
            pass

        def __enter__(self):
            state.events.append(("lock",))

        def __exit__(self, *exc):
            state.events.append(("unlock",))

    def install(team, args):
        state.events.append(("install",))
        print("installed guard")

    monkeypatch.setattr(cl, "git", Mock(side_effect=git))
    monkeypatch.setattr(cl, "run", Mock(side_effect=AssertionError("unexpected run")))
    monkeypatch.setattr(cl, "Lock", Lock)
    monkeypatch.setattr(cl, "cmd_install_hook", Mock(side_effect=install))
    monkeypatch.setattr(subprocess, "run", Mock(side_effect=AssertionError("unexpected subprocess")))
    return SimpleNamespace(team=team, args=SimpleNamespace(branch="release"), state=state)


def assert_refused(unit, capsys, message, *, fetch=False):
    with pytest.raises(SystemExit) as exc:
        cl.cmd_keep_sync(unit.team, unit.args)
    assert exc.value.code == 5
    err = capsys.readouterr().err
    assert message in err
    if unit.state.checked_out:
        assert "/scratch/other" in err
    assert not any(event[:2] == ("git", "update-ref") for event in unit.state.events)
    cl.cmd_install_hook.assert_not_called()
    assert any(event[:2] == ("git", "fetch") for event in unit.state.events) is fetch


def test_requires_v55_before_any_git(unit, capsys):
    unit.team.v55 = False
    unit.state.invalid = True
    assert_refused(unit, capsys, "keep-sync needs [land] v55")
    assert not unit.state.events


def test_invalid_branch_refused_before_fetch(unit, capsys):
    unit.args.branch = "bad..branch"
    unit.state.invalid = True
    assert_refused(unit, capsys, "not a branch name")


def test_base_refused_before_branch_keep_check(unit, capsys):
    unit.args.branch = "develop"
    assert_refused(unit, capsys, "is the base")


def test_unlisted_branch_refused_before_fetch(unit, capsys):
    unit.args.branch = "feature"
    assert_refused(unit, capsys, "not in branch_keep")


def test_guarded_kept_branch_refused_before_fetch(unit, capsys):
    unit.args.branch = "integration"
    assert_refused(unit, capsys, "guarded")


def test_checked_out_branch_refused_under_lock_before_fetch(unit, capsys):
    unit.state.checked_out = True
    assert_refused(unit, capsys, "checked out")
    assert ("lock",) in unit.state.events


def test_symbolic_kept_branch_refused_under_lock_before_fetch(unit, capsys):
    unit.state.symbolic = True
    assert_refused(unit, capsys, "is a symbolic ref to refs/heads/develop")
    assert ("lock",) in unit.state.events


def test_missing_local_branch_refused_after_fetch(unit, capsys):
    unit.state.missing = True
    assert_refused(unit, capsys, "no local", fetch=True)


def test_non_fast_forward_refused_after_fetch(unit, capsys):
    unit.state.diverged = True
    assert_refused(unit, capsys, "not a fast-forward", fetch=True)


def test_fetch_failure_exits_one_without_hook_or_move(unit, capsys):
    unit.state.fetch_fails = True
    with pytest.raises(SystemExit) as exc:
        cl.cmd_keep_sync(unit.team, unit.args)
    assert exc.value.code == 1
    cl.cmd_install_hook.assert_not_called()
    assert not any(event[:2] == ("git", "update-ref") for event in unit.state.events)


def test_already_current_does_not_rewrite_hook_or_move(unit, capsys):
    unit.state.same = True
    cl.cmd_keep_sync(unit.team, unit.args)
    assert capsys.readouterr().out.strip() == "release already at 111111111111"
    cl.cmd_install_hook.assert_not_called()
    assert not any(event[:2] == ("git", "update-ref") for event in unit.state.events)


def test_fast_forward_installs_hook_then_updates_with_expected_old(unit, capsys):
    cl.cmd_keep_sync(unit.team, unit.args)
    assert capsys.readouterr().out.splitlines()[-1] == "release 111111111111 -> 222222222222"
    cl.cmd_install_hook.assert_called_once()
    events = unit.state.events
    fetch = ("git", "fetch", "origin", "+refs/heads/release:refs/remotes/origin/release")
    update = ("git", "update-ref", "-m", "codeteam-land keep-sync: fast-forward to origin/release",
              "refs/heads/release", NEW, OLD)
    assert events.index(("lock",)) < events.index(fetch) < events.index(("install",)) < events.index(update) < events.index(("unlock",))


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

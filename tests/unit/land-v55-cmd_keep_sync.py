"""Unit contract for fast-forwarding an explicitly kept branch."""
import importlib
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_keep_sync")
REAL_INSTALL = cl.cmd_install_hook

OLD = "1111111111111111111111111111111111111111"
NEW = "2222222222222222222222222222222222222222"


@pytest.fixture
def unit(monkeypatch, tmp_path):
    # A symbolic or diverged branch is driven by the real-git keep-sync tests, so here the branch is neither.
    state = SimpleNamespace(invalid=False, checked_out=False, missing=False, same=False, fetch_fails=False, events=[])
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
            rc = 1
        elif args[0] == "fetch":
            rc = int(state.fetch_fails)
        elif args[0] == "rev-parse":
            if any("refs/remotes/origin/" in arg for arg in args):
                output = OLD if state.same else NEW
            else:
                rc = int(state.missing)
                output = "" if state.missing else OLD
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


@pytest.mark.parametrize("branch, state, message, fetch, locked", [
    pytest.param("bad..branch", "invalid", "not a branch name", False, False, id="invalid"),
    pytest.param("develop", None, "is the base", False, False, id="base"),
    pytest.param("feature", None, "not in branch_keep", False, False, id="unlisted"),
    pytest.param("integration", None, "guarded", False, False, id="guarded"),
    pytest.param("release", "checked_out", "checked out", False, True, id="checked-out"),
    pytest.param("release", "missing", "no local", True, False, id="missing"),
])
def test_keep_sync_refusals(unit, capsys, branch, state, message, fetch, locked):
    unit.args.branch = branch
    if state:
        setattr(unit.state, state, True)
    assert_refused(unit, capsys, message, fetch=fetch)
    if locked:
        assert ("lock",) in unit.state.events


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


def test_ccwuji_fast_forward_does_not_set_guard(unit, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cl, "cmd_install_hook", REAL_INSTALL)
    monkeypatch.setattr(cl, "out", Mock(return_value=str(tmp_path)))
    monkeypatch.setattr(cl, "install_union_logs", Mock())
    cl.cmd_keep_sync(unit.team, unit.args)
    assert capsys.readouterr().out.splitlines()[-1] == "release 111111111111 -> 222222222222"
    assert ("git", "update-ref", "-m", "codeteam-land keep-sync: fast-forward to origin/release",
            "refs/heads/release", NEW, OLD) in unit.state.events
    config = [event for event in unit.state.events if event[:3] == ("git", "config", "--local")]
    assert config == [("git", "config", "--local", "--get-regexp", r"^hook\.codeteam-land\."),
                      ("git", "config", "--local", "--unset-all", "hook.codeteam-land.event"),
                      ("git", "config", "--local", "--unset-all", "hook.codeteam-land.command"),
                      ("git", "config", "--local", "--get-regexp", r"^hook\.codeteam-land\.")]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

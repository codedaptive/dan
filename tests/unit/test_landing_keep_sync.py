# codechi:test zut
"""The kept branch must fast-forward under the lock with the original tip as the update condition."""
from types import SimpleNamespace
from unittest.mock import Mock
import pytest
from dan.landing.positions import sync as cl
from dan.fakes.team import RequestTeam
from dan.model.process import Result
from dan.testing.landing_folders import folder_case
from land_review_cases import review_ports  # noqa: F401

OLD = "1111111111111111111111111111111111111111"
NEW = "2222222222222222222222222222222222222222"


@pytest.fixture
def unit(monkeypatch, tmp_path, ports):
    state = SimpleNamespace(invalid=False, symbolic=False, diverged=False, checked_out=False, missing=False, same=False, fetch_fails=False, events=[])
    team = SimpleNamespace(repo=tmp_path / "repo", dir=tmp_path, cfg={"enabled": True},
                           m={"base": "develop", "branch_keep": ["release", "integration"]},
                           landing="landing", integration="integration", lab=False,
                           c=lambda key, default: default)

    def git(bundle, cwd, *args, check=True, **kwargs):
        state.events.append(("git", *args))
        rc, output = 0, ""
        if args[:2] == ("check-ref-format", "--branch"):
            rc = int(state.invalid)
        elif args[:3] == ("worktree", "list", "--porcelain"):
            output = "worktree /scratch/other\nbranch refs/heads/release\n" if state.checked_out else ""
        elif args[:2] == ("symbolic-ref", "-q"):
            rc, output = (0, "refs/heads/develop") if state.symbolic else (1, "")
        elif args[:2] == ("merge-base", "--is-ancestor"):
            assert args[2:] == (OLD, NEW)
            rc = int(state.diverged)
        elif args[0] == "fetch":
            rc = int(state.fetch_fails)
        elif args[0] == "rev-parse":
            if any("refs/remotes/origin/" in arg for arg in args):
                output = OLD if state.same else NEW
            else:
                rc = int(state.missing)
                output = "" if state.missing else OLD
        if rc and check:
            raise SystemExit(1)
        return SimpleNamespace(stdout=output + ("\n" if output else ""), stderr="", returncode=rc)

    class Lock:
        def __init__(self, bundle, team):
            pass

        def __enter__(self):
            state.events.append(("lock",))

        def __exit__(self, *exc):
            state.events.append(("unlock",))

    def install(bundle, team, args):
        state.events.append(("install",))
        print("installed guard")

    monkeypatch.setattr(cl, "git", Mock(side_effect=git))
    monkeypatch.setattr(cl, "Lock", Lock)
    monkeypatch.setattr(cl, "cmd_install_hook", Mock(side_effect=install))
    return SimpleNamespace(ports=ports, team=team, args=SimpleNamespace(branch="release"), state=state)


def assert_refused(unit, capsys, message, *, fetch=False):
    with pytest.raises(SystemExit) as exc:
        cl.cmd_keep_sync(unit.ports, unit.team, unit.args)
    assert exc.value.code == 5
    err = capsys.readouterr().err
    assert message in err
    if unit.state.checked_out:
        assert "/scratch/other" in err
    assert not any(event[:2] == ("git", "update-ref") for event in unit.state.events)
    cl.cmd_install_hook.assert_not_called()
    assert any(event[:2] == ("git", "fetch") for event in unit.state.events) is fetch


@pytest.mark.parametrize("branch, state, message, fetch, locked", [
    pytest.param("bad..branch", "invalid", "not a branch name", False, False, id="invalid"),
    pytest.param("develop", None, "is the base", False, False, id="base"),
    pytest.param("feature", None, "not in branch_keep", False, False, id="unlisted"),
    pytest.param("integration", None, "guarded", False, False, id="guarded"),
    pytest.param("release", "checked_out", "checked out", False, True, id="checked-out"),
    pytest.param("release", "symbolic", "is a symbolic ref to refs/heads/develop", False, True, id="symbolic"),
    pytest.param("release", "diverged", "not a fast-forward", True, True, id="rewritten"),
    pytest.param("release", "missing", "no local", True, False, id="missing"),
])
def test_keep_sync_refusals(unit, capsys, branch, state, message, fetch, locked):
    positions = unit.team.dir / "v55-positions.json"
    unit.ports.files.write_text(positions, '{"refs": {}}')
    unit.args.branch = branch
    if state:
        setattr(unit.state, state, True)
    assert_refused(unit, capsys, message, fetch=fetch)
    assert unit.ports.files.read_text(positions) == '{"refs": {}}'
    if locked:
        assert ("lock",) in unit.state.events


@pytest.mark.parametrize("configured,deadline", [(None, False), (7, False), (None, True), (7, True)])
def test_keep_sync_remote_timeout(configured, deadline, capsys):
    ports = folder_case(output=print)
    team = RequestTeam(ports)
    team.landing = "landing"
    team.m = {"base": "develop", "branch_keep": ["release"], "land": {"enabled": True}}
    if configured is not None:
        team.m["land"]["git_remote_timeout_seconds"] = configured

    def git(inv):
        args = inv.argv[1:]
        if args[0] == "symbolic-ref" or args[0] == "show":
            return 0, Result(1)
        if args[:2] == ("rev-parse", "--path-format=absolute"):
            return 0, Result(0, b"/team/repo/.git\n")
        if args[0] == "rev-parse":
            return 0, Result(0, (NEW if "refs/remotes/origin/release" in args else OLD).encode())
        return (121 if deadline and args[0] == "fetch" else 0), Result(0)

    ports.proc.programs["git"] = git
    ports.proc.run = Mock(wraps=ports.proc.run)
    if deadline:
        with pytest.raises(SystemExit) as exc:
            cl.cmd_keep_sync(ports, team, SimpleNamespace(branch="release"))
        assert exc.value.code == 1
        assert f"timed out after {configured or 120}s" in capsys.readouterr().err
        assert not ports.files.exists(team.repo / ".git/info/attributes")
    else:
        cl.cmd_keep_sync(ports, team, SimpleNamespace(branch="release"))
    calls = ports.proc.run.call_args_list
    assert any(c.args[0][1] == "fetch" for c in calls)
    assert all(c.kwargs.get("timeout") == ((configured or 120) if c.args[0][1] == "fetch" else None) for c in calls)
    assert any(c.args[0][1] == "update-ref" for c in calls) is not deadline


def test_fetch_failure_exits_one_without_hook_or_move(unit, capsys):
    unit.state.fetch_fails = True
    with pytest.raises(SystemExit) as exc:
        cl.cmd_keep_sync(unit.ports, unit.team, unit.args)
    assert exc.value.code == 1
    cl.cmd_install_hook.assert_not_called()
    assert not any(event[:2] == ("git", "update-ref") for event in unit.state.events)


def test_already_current_does_not_rewrite_hook_or_move(unit, capsys):
    unit.state.same = True
    cl.cmd_keep_sync(unit.ports, unit.team, unit.args)
    assert capsys.readouterr().out.strip() == "release already at 111111111111"
    cl.cmd_install_hook.assert_not_called()
    assert not any(event[:2] == ("git", "update-ref") for event in unit.state.events)


def test_fast_forward_installs_hook_then_updates_with_expected_old(unit, capsys):
    cl.cmd_keep_sync(unit.ports, unit.team, unit.args)
    assert capsys.readouterr().out.splitlines()[-1] == "release 111111111111 -> 222222222222"
    cl.cmd_install_hook.assert_called_once()
    events = unit.state.events
    fetch = ("git", "fetch", "origin", "+refs/heads/release:refs/remotes/origin/release")
    update = ("git", "update-ref", "-m", "codeteam-land keep-sync: fast-forward to origin/release",
              "refs/heads/release", NEW, OLD)
    assert events.index(("lock",)) < events.index(fetch) < events.index(("install",)) < events.index(update) < events.index(("unlock",))

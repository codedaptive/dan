# codechi:test zit
"""Initialization validates a lane selection and the manual prerequisites before writing."""
from types import SimpleNamespace

import pytest
from dan.model.process import Result
from dan.runtime.init import create


@pytest.mark.parametrize("case", ["hand-step", "dry-run", "unknown", "empty"])
def test_cmd_init_tiers(runtime_session, tmp_path, monkeypatch, capsys, case):
    team = SimpleNamespace(
        repo=tmp_path, base="main", m={}, product="example", repo_name="repo", mode="factory",
        root=tmp_path, design_wt_expected=lambda: tmp_path, team_file=tmp_path / "team.json",
        sessions_file=tmp_path / "sessions.json", assistants=[], links=[], pilot=[],
        lane_specs=[{"name": "app", "path": "."}],
    )
    ports = runtime_session.ports
    ports.proc.programs["git"] = lambda request: (0, Result(0, b"main\n"))
    monkeypatch.setattr(create.Packages, "refuse_unowned_packages", lambda session, team: None)
    monkeypatch.setattr(create, "hand_step_missing", lambda ports, team: "mission")
    args = SimpleNamespace(all_lanes=False, lanes={"empty": "", "unknown": "bad"}.get(case, "app"),
                           dry_run=case == "dry-run")
    if args.dry_run:
        monkeypatch.setattr(create, "init_worktrees", lambda *args: [("/lanes/app", "lane/app")])
        monkeypatch.setattr(create, "init_plan", lambda *args: ["  would run setup"])
        create.cmd_init(runtime_session, team, args)
        assert capsys.readouterr().out.splitlines()[-4:] == [
            "  would create worktree /lanes/app on lane/app", "  would run setup",
            "  would stop: mission", "  dry run: nothing changed"]
    else:
        error = {"hand-step": "init stops at a hand step", "unknown": "unknown lanes: bad",
                 "empty": "Choose lanes"}[case]
        with pytest.raises(SystemExit, match=error):
            create.cmd_init(runtime_session, team, args)
    assert not ports.files.exists(team.team_file)
    assert not ports.files.exists(team.sessions_file)


@pytest.mark.parametrize("landing,branch,dry_run,stop,expected,error", [
    pytest.param(True, "main", False, None, [("switch", "--detach", "main")], None, id="landing-attached"),
    pytest.param(True, "", False, None, [], None, id="landing-detached"),
    pytest.param(False, "main", False, None, [], None, id="lab-attached"),
    pytest.param(True, "main", True, None, [], None, id="dry-run"),
    pytest.param(True, "main", False, "mission", [], "init stops at a hand step", id="hand-step"),
    pytest.param(True, "feature", False, None, [], "detached at its tip", id="landing-other-branch"),
    pytest.param(False, "feature", False, None, [], "must be the checkout of main; it is on 'feature'",
                 id="lab-other-branch"),
])
def test_cmd_init_detaches_landing_base(runtime_session, tmp_path, monkeypatch,
                                         landing, branch, dry_run, stop, expected, error):
    team = SimpleNamespace(
        repo=tmp_path, base="main", m={"land": {"enabled": True}} if landing else {},
        product="example", repo_name="repo", mode="lab", root=tmp_path,
        design_wt_expected=lambda: tmp_path, team_file=tmp_path / "team.json",
        sessions_file=tmp_path / "sessions.json", assistants={}, links=[], pilot=[], lane_specs=[],
        pins={}, tiers=lambda: ["design"], manifest=tmp_path / "team.toml", home=tmp_path / "home",
        claude_source=None,
    )
    calls = []

    def git(job):
        assert job.argv[:3] == ("git", "-C", str(tmp_path))
        args = job.argv[3:]
        calls.append(args)
        if args == ("symbolic-ref", "-q", "--short", "HEAD"):
            return 0, Result(int(not branch), branch.encode())
        return 0, Result(0, b"base\n")

    class ReachedDocs(Exception):
        pass

    def stop_at_docs(*args):
        raise ReachedDocs

    runtime_session.ports.proc.programs["git"] = git
    monkeypatch.setattr(create.Packages, "refuse_unowned_packages", lambda session, team: None)
    monkeypatch.setattr(create, "hand_step_missing", lambda ports, team: stop)
    monkeypatch.setattr(create, "add_docs_seat", stop_at_docs)
    args = SimpleNamespace(all_lanes=False, lanes="", dry_run=dry_run)
    if error:
        with pytest.raises(SystemExit) as exc:
            create.cmd_init(runtime_session, team, args)
        assert error in str(exc.value)
    elif dry_run:
        create.cmd_init(runtime_session, team, args)
    else:
        with pytest.raises(ReachedDocs):
            create.cmd_init(runtime_session, team, args)
    assert [args for args in calls if args and args[0] == "switch"] == expected


def test_ensure_worktree_refuses_landing_integration_before_git(runtime_session, tmp_path):
    team = SimpleNamespace(repo=tmp_path, integration="integration", lab=False, m={"land": {"enabled": True}})
    with pytest.raises(SystemExit, match="integration"):
        runtime_session.ensure_worktree(team, {}, tmp_path / "worktree", branch="integration")
    assert not runtime_session.ports.proc.processes
    assert not runtime_session.ports.files.exists(tmp_path / "worktree")

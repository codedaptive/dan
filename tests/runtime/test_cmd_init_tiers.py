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


def test_ensure_worktree_refuses_landing_integration_before_git(runtime_session, tmp_path):
    team = SimpleNamespace(repo=tmp_path, integration="integration", lab=False, m={"land": {"enabled": True, "v55": False}})
    with pytest.raises(SystemExit, match="integration"):
        runtime_session.ensure_worktree(team, {}, tmp_path / "worktree", branch="integration")
    assert not runtime_session.ports.proc.processes
    assert not runtime_session.ports.files.exists(tmp_path / "worktree")

# codechi:test zit
"""Initialization validates a lane selection and the manual prerequisites before writing."""
from types import SimpleNamespace

import pytest
from dan.model.process import Result
from dan.runtime.init import create


@pytest.mark.parametrize("case", ["hand-step", "dry-run", "unknown", "empty", "covered-glob",
                                  "kept-covered", "all-kept-covered"])
def test_cmd_init_tiers(runtime_session, tmp_path, monkeypatch, capsys, case):
    team = SimpleNamespace(
        repo=tmp_path, base="main", m={}, product="example", repo_name="repo", mode="factory",
        root=tmp_path, design_wt_expected=lambda: tmp_path, team_file=tmp_path / "team.json",
        sessions_file=tmp_path / "sessions.json", assistants=[], links=[], pilot=[],
        lane_specs=[{"name": "app", "path": "."}],
    )
    ports = runtime_session.ports
    if case in ("covered-glob", "kept-covered", "all-kept-covered"):
        team.lane_specs = [{"name": "PersistenceKit", "path": "packages/kits/PersistenceKit",
                            "owns": ["packages/libs/SQLCipher"]}, {"glob": "packages/libs/*"}]
    if case in ("kept-covered", "all-kept-covered"):
        runtime_session.save_json(team.team_file, {"lanes": {
            "SQLCipher": {"path": "packages/libs/SQLCipher", "owns": []},
            "PersistenceKit": {"path": "packages/kits/PersistenceKit", "owns": ["packages/libs/SQLCipher"]},
        }})
        before = ports.files.read_bytes(team.team_file)
    ports.proc.programs["git"] = lambda request: (
        0, Result(0, b"SQLCipher\n" if "ls-tree" in request.argv else b"main\n"))
    monkeypatch.setattr(create.Packages, "refuse_unowned_packages", lambda session, team: None)
    monkeypatch.setattr(create, "hand_step_missing", lambda ports, team: "mission")
    args = SimpleNamespace(all_lanes=case in ("covered-glob", "all-kept-covered"),
                           lanes={"empty": "", "unknown": "bad", "kept-covered": "SQLCipher"}.get(case, "app"),
                           dry_run=case in ("dry-run", "covered-glob", "kept-covered", "all-kept-covered"))
    if args.dry_run:
        monkeypatch.setattr(create, "init_worktrees", lambda *args: [("/lanes/app", "lane/app")])
        monkeypatch.setattr(create, "init_plan", lambda *args: ["  would run setup"])
        create.cmd_init(runtime_session, team, args)
        lines = capsys.readouterr().out.splitlines()
        assert lines[-4:] == [
            "  would create worktree /lanes/app on lane/app", "  would run setup",
            "  would stop: mission", "  dry run: nothing changed"]
        if case == "covered-glob":
            assert "  lanes (1): PersistenceKit" in lines
            assert any("SQLCipher" in line and "PersistenceKit" in line for line in lines)
        if case == "kept-covered":
            assert "  lanes (1): SQLCipher" in lines
        if case == "all-kept-covered":
            assert not any("SQLCipher" in line and "covered" in line and "not added" in line for line in lines)
    else:
        error = {"hand-step": "init stops at a hand step", "unknown": "unknown lanes: bad",
                 "empty": "Choose lanes"}[case]
        with pytest.raises(SystemExit, match=error):
            create.cmd_init(runtime_session, team, args)
    if case in ("kept-covered", "all-kept-covered"):
        assert ports.files.read_bytes(team.team_file) == before
    else:
        assert not ports.files.exists(team.team_file)
    assert not ports.files.exists(team.sessions_file)


def test_ensure_worktree_refuses_landing_integration_before_git(runtime_session, tmp_path):
    team = SimpleNamespace(repo=tmp_path, integration="integration", lab=False, m={"land": {"enabled": True, "v55": False}})
    with pytest.raises(SystemExit, match="integration"):
        runtime_session.ensure_worktree(team, {}, tmp_path / "worktree", branch="integration")
    assert not runtime_session.ports.proc.processes
    assert not runtime_session.ports.files.exists(tmp_path / "worktree")

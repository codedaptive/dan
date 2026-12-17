# codechi:test rit
from contextlib import contextmanager
from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from dan.model.errors import JjError
from dan.model.process import Result
from dan.runtime.api_resume import builds
from dan.runtime.doors import integration
from dan.runtime.doors.checks import changed_paths, require_record
from dan.runtime.doors.squash import originals, squash_message
from dan.runtime.git import repo_name_of
from dan.runtime.planning import cut_base


def test_repo_name_comes_from_origin(runtime_session):
    ports = runtime_session.ports
    ports.proc.programs["git"] = lambda request: (0, Result(0, b"git@host:org/repo.git\n"))
    assert repo_name_of(ports, "/renamed") == "repo"


@pytest.mark.parametrize("case", ["ok", "missing-base", "diff-error"])
def test_changed_paths_keeps_both_sides_of_rename(runtime_session, case):
    ports = runtime_session.ports
    def git(call):
        if call.argv[3] == "merge-base":
            return 0, Result(0, b"" if case == "missing-base" else b"base")
        assert "--no-renames" in call.argv and "-z" in call.argv
        return 0, Result(int(case == "diff-error"), b"old path\0new\npath\0")
    ports.proc.programs["git"] = git
    if case == "ok":
        assert changed_paths(ports, "/tree", "main") == ["old path", "new\npath"]
    else:
        with pytest.raises(SystemExit, match="Nothing was pushed"):
            changed_paths(ports, "/tree", "main")


@pytest.mark.parametrize("covered", [True, False])
def test_push_requires_coverage_of_this_tree(runtime_session, covered):
    ports = runtime_session.ports
    team = SimpleNamespace(env={"ZONE": "cli"}, expand=str)
    def zone(call):
        assert call.argv == ("/tools/bin/zone-tool", "covered")
        assert call.cwd == "/tree" and call.env["ZONE"] == "cli"
        return 0, Result(int(not covered), stderr=b"changed tree")
    ports.proc.programs["/tools/bin/zone-tool"] = zone
    if covered:
        require_record(ports, team, "/tree", "cli")
    else:
        with pytest.raises(SystemExit, match="changed tree"):
            require_record(ports, team, "/tree", "cli")


def test_push_up_squash_body_lists_only_original_subjects(runtime_session):
    ports = runtime_session.ports
    def git(request):
        assert request.argv[3:] == ("log", "--reverse", "--format=%s", "base..HEAD")
        return 0, Result(0, b"Add the walls check\nFix push range\n")
    ports.proc.programs["git"] = git
    body = originals(ports, "/repo", "base..HEAD")
    assert squash_message("Push", body, ["Lane: cli"]) == (
        "Push\n\nSquashes:\nAdd the walls check\nFix push range\n\nLane: cli\n")


def test_promote_preserves_short_ids_oldest_first(runtime_session, tmp_path, monkeypatch):
    team = SimpleNamespace(m={}, repo=tmp_path, manifest="demo.toml", team_file=tmp_path / "team.json",
                           base="main", integration="integration", exchange="exchange")
    runtime_session.save_json(team.team_file, {"features": {"fix": {"state": "integration"}}})
    monkeypatch.setattr(integration, "tier_worktree", lambda ports, t, tier: tier)
    monkeypatch.setattr(integration, "require_clean", Mock())
    monkeypatch.setattr(integration, "require_ready", Mock())
    def git(call):
        if call.argv[3] == "rev-parse":
            return 0, Result(0, b"tip")
        assert call.argv[3:] == ("log", "--reverse", "--format=%h %s", "main..integration")
        return 0, Result(0, b"aa11 first\nbb22 second\n")
    runtime_session.ports.proc.programs["git"] = git
    squash = Mock(return_value=None)
    monkeypatch.setattr(integration, "squash_onto", squash)
    with pytest.raises(SystemExit, match="main has moved"):
        integration.cmd_promote(runtime_session, team, SimpleNamespace(message="publish"))
    assert squash.call_args.args[-1] == "publish\n\nFeatures: fix\nPromotes:\naa11 first\nbb22 second"
    runtime_session.release_team_lock()


@pytest.mark.parametrize("heads,expected", [("cut", "cut"), ("zone", "zone"), ("cut zone", None), (None, None)])
def test_plan_diff_needs_one_newest_base(runtime_session, heads, expected):
    git = Mock(side_effect=["zone", "cut", heads])
    assert cut_base(runtime_session.ports, "/tree", "cli", "base", git) == expected
    assert git.call_args.args == ("/tree", "merge-base", "--independent", "zone", "cut")


@pytest.mark.parametrize("busy,held,dry", [(False, False, False), (True, False, False),
                                          (False, True, False), (False, False, True)])
def test_zone_builds_clear_only_when_unoccupied_and_locked(runtime_session, tmp_path, shared_files, busy, held, dry):
    ports = runtime_session.ports
    path = tmp_path / "zwt/cli"
    build = path / ".build"
    shared_files.ensure_folder(build)
    shared_files.write_text(build / "obj", "obj")
    ports.clock.sleep(3 * 3600)
    ports.state.cwds = [str(build)] if busy else []
    locked = []
    @contextmanager
    def lock(repo, branch):
        assert branch == "zone/cli"
        if held:
            raise JjError("held")
        locked.append(branch)
        yield
        locked.pop()
    def git(request):
        assert locked
        return 0, Result(0)
    ports.zit_try_lock = lock
    ports.proc.programs["git"] = git
    builds._sweep_tree(runtime_session, SimpleNamespace(repo=tmp_path), {}, path, str(path), None,
                       False, "cli", "zone/cli", False, False, 1, dry)
    assert shared_files.exists(build / "obj") == (busy or held or dry)
    assert shared_files.is_dir(path) and not locked

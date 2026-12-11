import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def codeteam():
    environment = os.environ.copy()
    old = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        yield module
    finally:
        sys.dont_write_bytecode = old
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def setup_init(codeteam, monkeypatch):
    m = codeteam
    repo = Path("/fake/base/repo")
    paths = {"design": repo, "integration": Path("/fake/integration/repo"),
             "exchange": Path("/fake/exchange/repo")}
    t = SimpleNamespace(
        repo=repo, base="main", integration="integration", exchange="exchange", lab=False,
        m={"land": {"enabled": True, "landing": "landing"}},
        design_wt_expected=lambda: repo, product="example", mode="factory", repo_name="repo",
        root=Path("/fake/team"), home=Path("/fake/home"), general=Path("/fake/home/general"),
        team_file=Path("/fake/team.json"), sessions_file=Path("/fake/sessions.json"),
        assistants=[], links=[], pilot=[], pins={}, root_links={"shared": "/fake/shared"},
        session_links={}, manifest=Path("/fake/manifest"),
        tiers=lambda: ["design", "integration", "exchange"], tier_wt=lambda x: paths[x],
        tier_branch=lambda x: x, tier_dir=lambda x: Path("/fake/records") / x,
        int_wt=lambda: paths["integration"], ex_wt=lambda: paths["exchange"],
        staff=lambda: [], expand=lambda x: x,
    )
    team = {"lanes": {}}
    mocks = {}
    for name in ("git", "refuse_unowned_packages", "save_json", "seed_claude_home", "ensure_branch",
                 "ensure_worktree", "backup", "provision_claude", "make_session_folders",
                 "link", "render_roles", "write_restart_file", "say_line", "warn"):
        mocks[name] = Mock()
        monkeypatch.setattr(m, name, mocks[name])
    for name, value in (("hand_step_missing", None), ("install_catalog", None), ("make_designer_home", None),
                        ("halt_new_team", None), ("run_check_team", 0), ("run_land_entries", []),
                        ("add_herdr_team", []), ("init_plan", [])):
        mocks[name] = Mock(return_value=value)
        monkeypatch.setattr(m, name, mocks[name], raising=False)
    monkeypatch.setattr(m, "head_branch", lambda repo: "main")
    monkeypatch.setattr(m, "load_json", lambda path, default: team if path == t.team_file else {})
    monkeypatch.setattr(m, "discover_lanes", lambda t, base: {"app": {}} if getattr(t, "discover", False) else {})
    monkeypatch.setattr(m, "os", SimpleNamespace(path=SimpleNamespace(exists=lambda path: False)))
    monkeypatch.setattr(m, "lane_wt", lambda t, n, r: Path("/fake/lanes") / n)
    monkeypatch.setattr(m, "lane_branch", lambda t, n, r: "lane/" + n)
    monkeypatch.setattr(m, "lane_start", lambda t, r: "main")
    monkeypatch.setattr(m, "lane_repo", lambda t, r: repo)
    monkeypatch.setattr(m, "lane_cwd", lambda t, n, r: Path("/fake/lanes") / n)
    monkeypatch.setattr(m, "launch_dirs", lambda t, team: [])
    monkeypatch.setattr(m, "trust_folders", lambda dirs: (0, []))
    monkeypatch.setattr(m, "v55_provision", lambda t: None)
    mocks["mkdir"] = Mock()
    mocks["touch"] = Mock()
    monkeypatch.setattr(Path, "mkdir", lambda self, **kwargs: mocks["mkdir"](self, **kwargs))
    monkeypatch.setattr(Path, "touch", lambda self, **kwargs: mocks["touch"](self, **kwargs))
    monkeypatch.setattr(Path, "exists", lambda self: self == t.sessions_file)
    return m, t, mocks, paths


def args(dry=False, lanes=""):
    return SimpleNamespace(all_lanes=False, lanes=lanes, dry_run=dry, manifest="/fake/manifest")


@pytest.mark.parametrize("mode", ["v54_landing", "nonlanding_factory", "v55", "v55_without_landing", "v55_new", "hand_missing"])
def test_cmd_init_tiers(setup_init, monkeypatch, capsys, mode):
    m, t, calls, paths = setup_init
    if mode == "hand_missing":
        calls["hand_step_missing"].return_value = "X"
        with pytest.raises(SystemExit) as error:
            m.cmd_init(t, args())
        assert str(error.value) == "init stops at a hand step:\n  X"
        for name in ("save_json", "mkdir", "touch"):
            calls[name].assert_not_called()
        return
    if mode == "nonlanding_factory":
        t.m = {}
    if mode == "v55_without_landing":
        t.m = {"land": {"v55": True}}
    if mode.startswith("v55"):
        plan = SimpleNamespace(branch_line=Mock(), standing_worktree=lambda r: True)
        monkeypatch.setattr(m, "v55_provision", lambda t: plan)
    if mode == "v55_new":
        monkeypatch.setattr(Path, "exists", lambda self: False)
    calls["say_line"].side_effect = print
    m.cmd_init(t, args())
    output = capsys.readouterr().out.splitlines()
    assert ("(v5.5)" if mode.startswith("v55") else "(factory)") in output[0]
    expected = (f"done. Next: {m.TOOL_DIR}/v2/bin/codeteam2 up /fake/manifest" if mode.startswith("v55")
                else "done. Next: codeteam launch /fake/manifest all")
    assert output[-1] == expected
    if mode == "v55_new":
        assert output[-2] == f"Next: after one throwaway work order passes (docs/new-team.md step 11), remove {t.home}/HALTED"
    if mode == "v54_landing":
        assert calls["ensure_worktree"].call_count == 0
        assert [(c.args[2], c.args[3]) for c in calls["ensure_branch"].call_args_list] == [
            ("integration", "main"), ("exchange", "integration")]
        assert calls["mkdir"].call_args_list == [
            ((Path("/fake/home/roles"),), {"parents": True, "exist_ok": True}),
            ((Path("/fake/home/launch"),), {"parents": True, "exist_ok": True}),
            ((Path("/fake/base"),), {"parents": True, "exist_ok": True}),
        ]
    if mode == "nonlanding_factory":
        assert [(c.args[2], c.kwargs["branch"]) for c in calls["ensure_worktree"].call_args_list] == [
            (paths["integration"], "integration"), (paths["exchange"], "exchange")]
        assert [c.args[1] for c in calls["provision_claude"].call_args_list] == [
            paths["design"], paths["integration"], paths["exchange"]]
        assert set(c.args[0] for c in calls["link"].call_args_list) == {
            Path("/fake/base/shared"), Path("/fake/integration/shared"), Path("/fake/exchange/shared")}
    else:
        assert [c.args[1] for c in calls["provision_claude"].call_args_list] == [paths["design"]]
        assert [c.args[0] for c in calls["link"].call_args_list] == [Path("/fake/base/shared")]
    if mode == "v55":
        assert calls["ensure_worktree"].call_count == 0
    if mode == "v55_without_landing":
        assert all(c.args[2] not in (paths["integration"], paths["exchange"])
                   for c in calls["ensure_worktree"].call_args_list)


@pytest.mark.parametrize("landing,missing", [(False, None), (True, None), (True, "X")],
                         ids=["factory", "landing", "hand-missing"])
def test_dry_run_lists_only_worktrees_that_would_be_created(setup_init, capsys, landing, missing):
    m, t, calls, _ = setup_init
    calls["init_plan"].return_value = ["  would first", "  would second"]
    calls["hand_step_missing"].return_value = missing
    t.m = {"land": {"enabled": landing}}
    t.discover = True
    m.cmd_init(t, args(dry=True, lanes="app"))
    lines = capsys.readouterr().out.splitlines()
    worktrees = [line for line in lines if line.startswith("  would create worktree ")]
    expected = [] if landing else [
        "  would create worktree /fake/integration/repo on integration",
        "  would create worktree /fake/exchange/repo on exchange",
    ]
    expected.append("  would create worktree /fake/lanes/app on lane/app")
    assert worktrees == expected
    tail = ["  would first", "  would second"]
    if missing:
        tail.append("  would stop: X")
    tail.append("  dry run: nothing changed")
    assert lines[lines.index(worktrees[-1]) + 1:] == tail
    calls["ensure_branch"].assert_not_called()
    calls["ensure_worktree"].assert_not_called()
    calls["save_json"].assert_not_called()
    calls["mkdir"].assert_not_called()
    calls["touch"].assert_not_called()


def test_ensure_worktree_refuses_landing_integration_before_git(setup_init, monkeypatch):
    m, t, calls, _ = setup_init
    monkeypatch.undo()
    git = Mock(return_value=SimpleNamespace(returncode=0, stderr=""))
    monkeypatch.setattr(m, "git", git)
    monkeypatch.setattr(m, "branch_exists", lambda repo, branch: True)
    monkeypatch.setattr(m, "remember", Mock())
    monkeypatch.setattr(m, "say_line", Mock())
    monkeypatch.setattr(Path, "mkdir", Mock())
    monkeypatch.setattr(Path, "exists", lambda self: False)
    with pytest.raises(SystemExit, match="integration"):
        m.ensure_worktree(t, {}, Path("/fake/worktree"), branch="integration")
    git.assert_not_called()
    Path.mkdir.assert_not_called()

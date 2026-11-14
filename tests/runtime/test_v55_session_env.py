import importlib.machinery
import importlib.util
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
ON = {"land": {"v55": True}}
OFF = [{}, {"land": {"v55": False}}, {"land": {"v55": "true"}}, {"land": {"v55": 1}}]
OFF_IDS = ["absent", "false", "string", "integer"]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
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
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


@pytest.fixture
def team(tmp_path):
    (tmp_path / "launch").mkdir()
    return SimpleNamespace(
        isolate=False, m={}, home=tmp_path, root=tmp_path,
        team_file=tmp_path / "team.json", manifest=tmp_path / "team.toml", env={},
        ledger=lambda n: tmp_path / "ledger" / n, compact_window_of=lambda n: None,
        effort_of=lambda n: None, lane_dir=lambda n: tmp_path, cmd=lambda v: f"codeteam {v}",
        expand=lambda v: v, scratchpad=lambda n: tmp_path / "scratch" / n, ex_wt=lambda: tmp_path,
    )


@pytest.fixture
def calls(codeteam, monkeypatch):
    recorded = []

    def run(argv, **kwargs):
        recorded.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(codeteam.subprocess, "run", run)
    return recorded


def launch(codeteam, team):
    return codeteam.write_launch_script(
        team, "orc", team.root, "Orc-Test", "", team.root / "role.md", "", "model", "sid", False,
    ).read_text()


def jj_calls(calls):
    return [argv for argv in calls if len(argv) >= 3 and argv[-1] == "jj-config"]


def test_session_path_head_v55_on(codeteam, team):
    team.m = ON
    assert codeteam.session_path_head(team) == [f"{codeteam.TOOL_DIR}/share/jj-wrapper", f"{codeteam.TOOL_DIR}/bin"]


@pytest.mark.parametrize("manifest", OFF, ids=OFF_IDS)
def test_session_path_head_v55_off(codeteam, team, manifest):
    team.m = manifest
    assert codeteam.session_path_head(team) == [f"{codeteam.TOOL_DIR}/bin"]


@pytest.mark.parametrize("manifest", [ON, *OFF], ids=["on", *OFF_IDS])
def test_session_env_keeps_defaults_and_overrides(codeteam, team, manifest):
    team.m = manifest
    team.env = {"BASH_DEFAULT_TIMEOUT_MS": "123", "CUSTOM": "value"}
    assert codeteam.session_env(team) == {
        **codeteam.SESSION_ENV_DEFAULTS, "BASH_DEFAULT_TIMEOUT_MS": "123", "CUSTOM": "value",
    }


def test_session_env_v55_removes_jj_config(codeteam, team):
    team.m = ON
    team.env = {"JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value"}
    assert codeteam.session_env(team) == {**codeteam.SESSION_ENV_DEFAULTS, "CUSTOM": "value"}


@pytest.mark.parametrize("manifest", OFF, ids=OFF_IDS)
def test_session_env_off_keeps_jj_config(codeteam, team, manifest):
    team.m = manifest
    team.env = {"JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value"}
    assert codeteam.session_env(team) == {
        **codeteam.SESSION_ENV_DEFAULTS, "JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value",
    }


@pytest.mark.parametrize("manifest", OFF, ids=OFF_IDS)
def test_ensure_jj_config_off_does_not_run(codeteam, team, calls, manifest):
    team.m = manifest
    assert codeteam.ensure_jj_config(team) is None
    assert calls == []


def test_ensure_jj_config_on_runs_once(codeteam, team, calls):
    team.m = ON
    assert codeteam.ensure_jj_config(team) is None
    assert calls == [[f"{codeteam.TOOL_DIR}/bin/codeteam-land", str(team.manifest), "jj-config"]]


@pytest.mark.parametrize("error", [FileNotFoundError("missing"), subprocess.TimeoutExpired("codeteam-land", 10)], ids=["missing", "timeout"])
def test_ensure_jj_config_run_errors_raise_runtime_error(codeteam, team, monkeypatch, error):
    team.m = ON

    def run(argv, **kwargs):
        raise error

    monkeypatch.setattr(codeteam.subprocess, "run", run)
    with pytest.raises(RuntimeError):
        codeteam.ensure_jj_config(team)


def test_ensure_jj_config_nonzero_names_command(codeteam, team, monkeypatch):
    team.m = ON
    monkeypatch.setattr(codeteam.subprocess, "run", lambda argv, **kwargs: subprocess.CompletedProcess(argv, 1, stdout="", stderr=""))
    with pytest.raises(RuntimeError, match="jj-config"):
        codeteam.ensure_jj_config(team)


def test_launch_v55_effective_path_order(codeteam, team, calls):
    team.m = ON
    lines = launch(codeteam, team).splitlines()
    path = "/usr/bin:/bin"
    for line in lines:
        if line.startswith('export PATH="') and line.endswith(':$PATH"'):
            path = line[len('export PATH="'):-len('$PATH"')] + path
    assert path.split(":")[:3] == [f"{codeteam.TOOL_DIR}/share/jj-wrapper", f"{codeteam.TOOL_DIR}/bin", "/opt/homebrew/bin"]


def test_launch_v55_unsets_jj_config_after_path(codeteam, team, calls):
    team.m = ON
    team.env = {"JJ_CONFIG": "/x/jj.toml"}
    lines = launch(codeteam, team).splitlines()
    assert not any(line.startswith("export JJ_CONFIG=") for line in lines)
    assert "unset JJ_CONFIG" in lines
    assert lines.index("unset JJ_CONFIG") > max(i for i, line in enumerate(lines) if line.startswith('export PATH='))


def test_launch_v55_ensures_jj_config(codeteam, team, calls):
    team.m = ON
    launch(codeteam, team)
    assert jj_calls(calls) == [[f"{codeteam.TOOL_DIR}/bin/codeteam-land", str(team.manifest), "jj-config"]]


def test_launch_v55_config_failure_raises(codeteam, team, monkeypatch):
    team.m = ON

    def run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 1 if argv[-1] == "jj-config" else 0, stdout="", stderr="")

    monkeypatch.setattr(codeteam.subprocess, "run", run)
    with pytest.raises(RuntimeError):
        launch(codeteam, team)


@pytest.mark.parametrize("manifest", [{}, {"land": {"enabled": True}}], ids=["absent", "landing"])
def test_launch_off_preserves_path_and_jj_config(codeteam, team, calls, manifest):
    team.m = manifest
    team.env = {"JJ_CONFIG": "/x/jj.toml"}
    script = launch(codeteam, team)
    assert f'export PATH="{codeteam.TOOL_DIR}/bin:$PATH"' in script.splitlines()
    assert "jj-wrapper" not in script
    assert "unset JJ_CONFIG" not in script
    assert "export JJ_CONFIG='/x/jj.toml'" in script.splitlines()
    assert jj_calls(calls) == []


@pytest.mark.parametrize("manifest", [ON, {}, {"land": {"enabled": True}}], ids=["on", "off", "landing"])
def test_launch_always_includes_homebrew_path(codeteam, team, calls, manifest):
    team.m = manifest
    assert 'export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"' in launch(codeteam, team).splitlines()


@pytest.mark.parametrize(
    "manifest,expected",
    [({"land": {"enabled": True, "v55": True}}, "zone-v55.md"),
     ({"land": {"enabled": True, "v55": False}}, "zone-land.md"),
     ({}, None), ({"land": {"v55": True}}, None)],
    ids=["landing-v55", "landing-off", "no-land", "v55-without-enabled"],
)
def test_land_template_selects_by_manifest(codeteam, team, tmp_path, manifest, expected):
    team.m = manifest
    (tmp_path / "zone-land.md").write_text("land")
    (tmp_path / "zone-v55.md").write_text("v55")
    assert codeteam.land_template(team, tmp_path, "zone") == (tmp_path / expected if expected else None)


def test_land_template_v55_falls_back_to_land(codeteam, team, tmp_path):
    team.m = {"land": {"enabled": True, "v55": True}}
    (tmp_path / "zone-land.md").write_text("land")
    assert codeteam.land_template(team, tmp_path, "zone") == tmp_path / "zone-land.md"


def test_land_template_missing_files_returns_none(codeteam, team, tmp_path):
    team.m = {"land": {"enabled": True, "v55": True}}
    assert codeteam.land_template(team, tmp_path, "zone") is None


@pytest.fixture
def role_team(codeteam, team, monkeypatch):
    team.assistants = {"Kong": {}, "Nagatha": {"role": "nagatha"}}
    team.links = []
    team.repo = team.root
    team.batch = 0
    team.exchange = "exchange"
    team.guard = "Kong"
    team.prefix = "lane/"
    team.local_only = False
    team.lab = False      # production's land_role_values() reads these for a v5.4 role (D466, merge 19)
    team.base, team.integration = "main", "integration"
    team.lane_channel = lambda name: team.root / name
    team.assistant_cwd = lambda name: team.root
    team.assistant_channel = lambda name: team.root / name
    team.assistant_links = lambda name: []
    team.tier_of = lambda name: None
    team.lane_class_of = lambda name: (None, None, "coder")
    team.unit_wt = lambda name, feature: team.root / name / feature
    team.staff = lambda: ["orc", "Kong", "Nagatha"]
    monkeypatch.setattr(codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(codeteam, "common_values", lambda t: {})
    monkeypatch.setattr(codeteam, "promotion_text", lambda t: "")
    monkeypatch.setattr(codeteam, "lane_wt", lambda t, name, lane: t.root)
    monkeypatch.setattr(codeteam, "lane_cwd", lambda t, name, lane: t.root)
    monkeypatch.setattr(codeteam, "lane_branch", lambda t, name, lane: "lane/cli")
    monkeypatch.setattr(codeteam, "branch_rows", lambda t, branch: "")
    monkeypatch.setattr(codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(codeteam, "relink_claude", lambda t, lanes: None)
    return team


@pytest.mark.parametrize(
    "manifest,role,expected",
    [
        ({"land": {"enabled": True, "v55": True}}, "cli", "# codeteam lane: cli (branch flow v5.5)"),
        ({"land": {"enabled": True, "v55": True}}, "Kong", "# codeteam assistant: Kong (approval, branch flow v5.5)"),
        ({"land": {"enabled": True, "v55": True}}, "Nagatha", "# codeteam assistant: Nagatha (builder, branch flow v5.5)"),
        ({"land": {"enabled": True}}, "cli", "# codeteam lane: cli (branch flow v5)"),
        ({"land": {"enabled": True}}, "Kong", "# codeteam assistant: Kong (review, branch flow v5)"),
        ({"land": {"enabled": True}}, "Nagatha", "# codeteam assistant: Nagatha (builder, branch flow v5)"),
    ],
    ids=["v55-lane", "v55-kong", "v55-nagatha", "v54-lane", "v54-kong", "v54-nagatha"],
)
def test_render_roles_selects_landing_template(codeteam, role_team, manifest, role, expected):
    role_team.m = manifest
    lanes = {"lanes": {"cli": {"role": "zone", "path": "cli", "job": "", "guide": ""}}}
    codeteam.render_roles(role_team, lanes)
    assert (role_team.home / "roles" / f"{role}.md").read_text().splitlines()[0] == expected

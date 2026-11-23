import json
import subprocess
from types import SimpleNamespace

import pytest


ON = {"land": {"v55": True}}
OFF = [{}, {"land": {"v55": False}}, {"land": {"v55": "true"}}, {"land": {"v55": 1}}]
OFF_IDS = ["absent", "false", "string", "integer"]


def set_manifest(team, manifest):
    team.m = manifest
    land = manifest.get("land")
    text = "" if land is None else "[land]\n" + "".join(
        f"{key} = {json.dumps(value)}\n" for key, value in land.items()
    )
    team.manifest.write_text(text)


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
def calls(runtime_codeteam, monkeypatch):
    recorded = []

    def run(argv, **kwargs):
        recorded.append(argv)
        return subprocess.CompletedProcess(argv, 0, stdout="", stderr="")

    monkeypatch.setattr(runtime_codeteam.subprocess, "run", run)
    return recorded


def launch(runtime_codeteam, team):
    return runtime_codeteam.write_launch_script(
        team, "orc", team.root, "Orc-Test", "", team.root / "role.md", "", "model", "sid", False,
    ).read_text()


def jj_calls(calls):
    return [argv for argv in calls if len(argv) >= 3 and argv[-1] == "jj-config"]


@pytest.mark.parametrize(
    "manifest,expected",
    [
        ({"land": {"v55": True, "history": "mr"}}, ["bin"]),
        ({"land": {"v55": True}}, ["share/jj-wrapper", "bin"]),
        ({"land": {"v55": True, "history": "jj"}}, ["share/jj-wrapper", "bin"]),
    ],
    ids=["mr", "jj-absent", "jj-explicit"],
)
def test_session_path_head_v55_on(runtime_codeteam, team, manifest, expected):
    set_manifest(team, manifest)
    assert runtime_codeteam.session_path_head(team) == [f"{runtime_codeteam.TOOL_DIR}/{part}" for part in expected]


@pytest.mark.parametrize("manifest", OFF, ids=OFF_IDS)
def test_session_path_head_v55_off(runtime_codeteam, team, manifest):
    set_manifest(team, manifest)
    assert runtime_codeteam.session_path_head(team) == [f"{runtime_codeteam.TOOL_DIR}/bin"]


@pytest.mark.parametrize("manifest", [ON, *OFF], ids=["on", *OFF_IDS])
def test_session_env_keeps_defaults_and_overrides(runtime_codeteam, team, manifest):
    team.m = manifest
    team.env = {"BASH_DEFAULT_TIMEOUT_MS": "123", "CUSTOM": "value"}
    assert runtime_codeteam.session_env(team) == {
        **runtime_codeteam.SESSION_ENV_DEFAULTS, "BASH_DEFAULT_TIMEOUT_MS": "123", "CUSTOM": "value",
    }


def test_session_env_v55_removes_jj_config(runtime_codeteam, team):
    team.m = ON
    team.env = {"JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value"}
    assert runtime_codeteam.session_env(team) == {**runtime_codeteam.SESSION_ENV_DEFAULTS, "CUSTOM": "value"}


@pytest.mark.parametrize("manifest", OFF, ids=OFF_IDS)
def test_session_env_off_keeps_jj_config(runtime_codeteam, team, manifest):
    team.m = manifest
    team.env = {"JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value"}
    assert runtime_codeteam.session_env(team) == {
        **runtime_codeteam.SESSION_ENV_DEFAULTS, "JJ_CONFIG": "/x/jj.toml", "CUSTOM": "value",
    }


@pytest.mark.parametrize("manifest", OFF, ids=OFF_IDS)
def test_ensure_jj_config_off_does_not_run(runtime_codeteam, team, calls, manifest):
    team.m = manifest
    assert runtime_codeteam.ensure_jj_config(team) is None
    assert calls == []


def test_ensure_jj_config_on_runs_once(runtime_codeteam, team, calls):
    team.m = ON
    assert runtime_codeteam.ensure_jj_config(team) is None
    assert calls == [[f"{runtime_codeteam.TOOL_DIR}/bin/codeteam-land", str(team.manifest), "jj-config"]]


@pytest.mark.parametrize("error", [FileNotFoundError("missing"), subprocess.TimeoutExpired("codeteam-land", 10)], ids=["missing", "timeout"])
def test_ensure_jj_config_run_errors_raise_runtime_error(runtime_codeteam, team, monkeypatch, error):
    team.m = ON

    def run(argv, **kwargs):
        raise error

    monkeypatch.setattr(runtime_codeteam.subprocess, "run", run)
    with pytest.raises(RuntimeError):
        runtime_codeteam.ensure_jj_config(team)


def test_ensure_jj_config_nonzero_names_command(runtime_codeteam, team, monkeypatch):
    team.m = ON
    monkeypatch.setattr(runtime_codeteam.subprocess, "run", lambda argv, **kwargs: subprocess.CompletedProcess(argv, 1, stdout="", stderr=""))
    with pytest.raises(RuntimeError, match="jj-config"):
        runtime_codeteam.ensure_jj_config(team)


@pytest.mark.parametrize(
    "manifest,with_jj_config,path_head",
    [
        (ON, False, ["share/jj-wrapper", "bin"]),
        (ON, True, ["share/jj-wrapper", "bin"]),
        ({"land": {"v55": True, "history": "mr"}}, True, ["bin"]),
    ],
    ids=["default", "jj-config", "mr"],
)
def test_launch_v55(runtime_codeteam, team, calls, manifest, with_jj_config, path_head):
    set_manifest(team, manifest)
    if with_jj_config:
        team.env = {"JJ_CONFIG": "/x/jj.toml"}
    lines = launch(runtime_codeteam, team).splitlines()
    path = "/usr/bin:/bin"
    for line in lines:
        if line.startswith('export PATH="') and line.endswith(':$PATH"'):
            path = line[len('export PATH="'):-len('$PATH"')] + path
    expected = [f"{runtime_codeteam.TOOL_DIR}/{part}" for part in path_head] + ["/opt/homebrew/bin"]
    assert path.split(":")[:len(expected)] == expected
    if manifest["land"].get("history") == "mr":
        assert "jj-wrapper" not in path
    if with_jj_config:
        assert not any(line.startswith("export JJ_CONFIG=") for line in lines)
        assert "unset JJ_CONFIG" in lines
        assert lines.index("unset JJ_CONFIG") > max(i for i, line in enumerate(lines) if line.startswith('export PATH='))
    assert jj_calls(calls) == [[f"{runtime_codeteam.TOOL_DIR}/bin/codeteam-land", str(team.manifest), "jj-config"]]


def test_launch_v55_config_failure_raises(runtime_codeteam, team, monkeypatch):
    set_manifest(team, ON)

    def run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, 1 if argv[-1] == "jj-config" else 0, stdout="", stderr="")

    monkeypatch.setattr(runtime_codeteam.subprocess, "run", run)
    with pytest.raises(RuntimeError):
        launch(runtime_codeteam, team)


@pytest.mark.parametrize("manifest", [{}, {"land": {"enabled": True}}], ids=["absent", "landing"])
def test_launch_off_preserves_path_and_jj_config(runtime_codeteam, team, calls, manifest):
    set_manifest(team, manifest)
    team.env = {"JJ_CONFIG": "/x/jj.toml"}
    script = launch(runtime_codeteam, team)
    assert f'export PATH="{runtime_codeteam.TOOL_DIR}/bin:$PATH"' in script.splitlines()
    assert "jj-wrapper" not in script
    assert "unset JJ_CONFIG" not in script
    assert "export JJ_CONFIG='/x/jj.toml'" in script.splitlines()
    assert jj_calls(calls) == []


@pytest.mark.parametrize("manifest", [ON, {}, {"land": {"enabled": True}}], ids=["on", "off", "landing"])
def test_launch_always_includes_homebrew_path(runtime_codeteam, team, calls, manifest):
    set_manifest(team, manifest)
    assert 'export PATH="/opt/homebrew/bin:$HOME/.local/bin:$PATH"' in launch(runtime_codeteam, team).splitlines()


@pytest.mark.parametrize(
    "manifest,expected",
    [({"land": {"enabled": True, "v55": True}}, "zone-v55.md"),
     ({"land": {"enabled": True, "v55": False}}, "zone-land.md"),
     ({}, None), ({"land": {"v55": True}}, None)],
    ids=["landing-v55", "landing-off", "no-land", "v55-without-enabled"],
)
def test_land_template_selects_by_manifest(runtime_codeteam, team, tmp_path, manifest, expected):
    team.m = manifest
    (tmp_path / "zone-land.md").write_text("land")
    (tmp_path / "zone-v55.md").write_text("v55")
    assert runtime_codeteam.land_template(team, tmp_path, "zone") == (tmp_path / expected if expected else None)


def test_land_template_v55_falls_back_to_land(runtime_codeteam, team, tmp_path):
    team.m = {"land": {"enabled": True, "v55": True}}
    (tmp_path / "zone-land.md").write_text("land")
    assert runtime_codeteam.land_template(team, tmp_path, "zone") == tmp_path / "zone-land.md"


def test_land_template_missing_files_returns_none(runtime_codeteam, team, tmp_path):
    team.m = {"land": {"enabled": True, "v55": True}}
    assert runtime_codeteam.land_template(team, tmp_path, "zone") is None


@pytest.fixture
def role_team(runtime_codeteam, team, monkeypatch):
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
    monkeypatch.setattr(runtime_codeteam, "sync_lanes", lambda t, lanes: None)
    monkeypatch.setattr(runtime_codeteam, "common_values", lambda t: {})
    monkeypatch.setattr(runtime_codeteam, "promotion_text", lambda t: "")
    monkeypatch.setattr(runtime_codeteam, "lane_wt", lambda t, name, lane: t.root)
    monkeypatch.setattr(runtime_codeteam, "lane_cwd", lambda t, name, lane: t.root)
    monkeypatch.setattr(runtime_codeteam, "lane_branch", lambda t, name, lane: "lane/cli")
    monkeypatch.setattr(runtime_codeteam, "branch_rows", lambda t, branch: "")
    monkeypatch.setattr(runtime_codeteam, "folders_section", lambda t, lanes, name: "")
    monkeypatch.setattr(runtime_codeteam, "relink_claude", lambda t, lanes: None)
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
def test_render_roles_selects_landing_template(runtime_codeteam, role_team, manifest, role, expected):
    role_team.m = manifest
    lanes = {"lanes": {"cli": {"role": "zone", "path": "cli", "job": "", "guide": ""}}}
    runtime_codeteam.render_roles(role_team, lanes)
    assert (role_team.home / "roles" / f"{role}.md").read_text().splitlines()[0] == expected

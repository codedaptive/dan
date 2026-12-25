# codechi:test zit
from dan.runtime.init import checks
from dan.ports.files import HomePaths


def ports(files, env=None):
    result = HomePaths()
    result.files = files
    result.home = files.home
    result.env = {} if env is None else env
    return result

import json
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(
    "case",
    ["default-present", "default-absent", "relative-present"],
)
def test_mission_missing(case, tmp_path, shared_files):
    home = tmp_path / "home"
    shared_files.ensure_folder(home)
    manifest_dir = tmp_path / "manifest"
    shared_files.ensure_folder(manifest_dir)
    team = SimpleNamespace(home=home, manifest=manifest_dir / "team.toml", m={})
    if case == "default-present":
        shared_files.write_text(home / "MISSION.md", "A mission\n")
    elif case == "relative-present":
        team.m["mission"] = "mission.md"
        shared_files.write_text(manifest_dir / "mission.md", "A mission\n")

    result = checks.mission_missing(ports(shared_files), team)
    if case == "default-absent":
        assert result == (
            f"step 1, mission: write {home / 'MISSION.md'} from the mission template "
            f'(docs/mission-template.md), or set mission = "<path>" in {team.manifest}'
        )
    else:
        assert result is None


@pytest.mark.parametrize(
    "case",
    ["allowed", "absent", "not-allowed", "asked", "config-dir-env", "config-dir-manifest", "config-dir-absent",
     "config-dir-relative", "config-dir-expanded"],
)
def test_claude_settings_missing(case, tmp_path, shared_files):
    settings = tmp_path / ".claude" / "settings.json"
    process_env = {}
    manifest_env = {}
    expected_path = settings
    if case in ("config-dir-env", "config-dir-absent"):
        process_env["CLAUDE_CONFIG_DIR"] = str(tmp_path / "cfg")
        expected_path = tmp_path / "cfg" / "settings.json"
        if case == "config-dir-env":
            settings = expected_path
    elif case == "config-dir-manifest":
        process_env["CLAUDE_CONFIG_DIR"] = str(tmp_path / "cfg-other")
        manifest_env["CLAUDE_CONFIG_DIR"] = str(tmp_path / "cfg-m")
        settings = tmp_path / "cfg-m" / "settings.json"
        expected_path = settings
    elif case == "config-dir-relative":
        process_env["CLAUDE_CONFIG_DIR"] = "cfg-rel"
        settings = tmp_path / "team" / "cfg-rel" / "settings.json"
    elif case == "config-dir-expanded":
        manifest_env["CLAUDE_CONFIG_DIR"] = "{home}/cfg-x"
        settings = tmp_path / "cfg-x" / "settings.json"
    if case != "absent":
        shared_files.ensure_folder(settings.parent)
        tool = "mcp__plugin_mootx01_memory__moot_memory_search"
        permissions = {"allow": [tool] if case != "not-allowed" else ["Read"]}
        if case == "asked":
            permissions["ask"] = [tool]
        shared_files.write_text(settings, json.dumps({"permissions": permissions}))
    team = SimpleNamespace(env=manifest_env, expand=lambda v: v.replace("{home}", str(tmp_path)), root=tmp_path / "team")
    result = checks.claude_settings_missing(ports(shared_files, process_env), team)
    if case in ("allowed", "config-dir-env", "config-dir-manifest", "config-dir-relative", "config-dir-expanded"):
        assert result is None
    else:
        assert result == (
            f"step 9, settings: {expected_path} (Bob's) must allow the moot memory tools agents use daily "
            "(for example mcp__plugin_mootx01_memory__moot_memory_search in permissions.allow) and ask for none of them"
        )


@pytest.mark.parametrize(
    "results, expected, expected_calls",
    [
        pytest.param((None, None, None), None, ["mission", "repo", "settings"], id="all-present"),
        pytest.param(("X", None, None), "X", ["mission"], id="first-missing"),
        pytest.param((None, None, "Z"), "Z", ["mission", "repo", "settings"], id="third-missing"),
    ],
)
def test_hand_step_missing(results, expected, expected_calls, tmp_path, shared_files, monkeypatch):
    calls = []
    team = SimpleNamespace(sessions_file=tmp_path / "sessions.json")

    def check(name, result):
        def run(_ports, actual_team):
            assert actual_team is team
            calls.append(name)
            return result
        return run

    monkeypatch.setattr(checks, "mission_missing", check("mission", results[0]))
    monkeypatch.setattr(checks, "repo_access_missing", check("repo", results[1]))
    monkeypatch.setattr(checks, "claude_settings_missing", check("settings", results[2]))
    assert checks.hand_step_missing(ports(shared_files), team) == expected
    assert calls == expected_calls

import json
import os
from pathlib import Path
import shutil
import subprocess
from types import SimpleNamespace

import pytest


@pytest.mark.parametrize(
    "case",
    ["default-present", "default-absent", "relative-present"],
)
def test_mission_missing(case, tmp_path, load_session_module):
    home = tmp_path / "home"
    home.mkdir()
    manifest_dir = tmp_path / "manifest"
    manifest_dir.mkdir()
    team = SimpleNamespace(home=home, manifest=manifest_dir / "team.toml", m={})
    if case == "default-present":
        (home / "MISSION.md").write_text("A mission\n")
    elif case == "relative-present":
        team.m["mission"] = "mission.md"
        (manifest_dir / "mission.md").write_text("A mission\n")

    module = load_session_module("init/mission_missing", SimpleNamespace(Path=Path))
    result = module.mission_missing(team)
    if case == "default-absent":
        assert result == (
            f"step 1, mission: write {home / 'MISSION.md'} from the mission template "
            f'(docs/mission-template.md), or set mission = "<path>" in {team.manifest}'
        )
    else:
        assert result is None


@pytest.mark.parametrize(
    "case",
    ["reachable-authenticated", "no-origin", "unreachable", "not-authenticated"],
)
def test_repo_access_missing(case, tmp_path, monkeypatch, load_session_module):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    repo = tmp_path / "repo"
    origin = tmp_path / "origin.git"
    subprocess.run(["git", "init", str(repo)], check=True, capture_output=True, text=True)
    if case != "unreachable":
        subprocess.run(["git", "init", "--bare", str(origin)], check=True, capture_output=True, text=True)
    if case != "no-origin":
        subprocess.run(
            ["git", "-C", str(repo), "remote", "add", "origin", str(origin)],
            check=True, capture_output=True, text=True,
        )
    gh = tmp_path / "gh"
    gh.write_text("#!/bin/sh\nexit " + ("1" if case == "not-authenticated" else "0") + "\n")
    gh.chmod(0o755)
    monkeypatch.setenv("CODETEAM_GH", str(gh))
    team = SimpleNamespace(repo=repo, repo_name="example")
    host = SimpleNamespace(os=os, subprocess=subprocess, shutil=shutil)
    module = load_session_module("init/repo_access_missing", host)
    result = module.repo_access_missing(team)

    if case == "no-origin":
        assert result == (
            f"step 2, repo: {repo} has no origin; gh repo create codedaptive/example --private, then "
            f"git -C {repo} remote add origin https://github.com/codedaptive/example.git"
        )
    elif case == "unreachable":
        assert result.startswith(f"step 2, repo: origin {origin} is not reachable (")
        assert result.endswith("); fix the remote or run gh auth login")
    elif case == "not-authenticated":
        assert result == "step 2, repo: gh is not authenticated; run gh auth login"
    else:
        assert result is None


@pytest.mark.parametrize(
    "case",
    ["allowed", "absent", "not-allowed", "asked"],
)
def test_claude_settings_missing(case, tmp_path, monkeypatch, load_session_module):
    monkeypatch.setenv("HOME", str(tmp_path))
    settings = tmp_path / ".claude" / "settings.json"
    if case != "absent":
        settings.parent.mkdir()
        tool = "mcp__plugin_mootx01_memory__moot_memory_search"
        permissions = {"allow": [tool] if case != "not-allowed" else ["Read"]}
        if case == "asked":
            permissions["ask"] = [tool]
        settings.write_text(json.dumps({"permissions": permissions}))
    module = load_session_module("init/claude_settings_missing", SimpleNamespace(Path=Path, json=json))
    result = module.claude_settings_missing(SimpleNamespace())
    if case == "allowed":
        assert result is None
    else:
        assert result == (
            "step 9, settings: ~/.claude/settings.json (Bob's) must allow the moot memory tools agents use daily "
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
def test_hand_step_missing(results, expected, expected_calls, load_session_module):
    calls = []
    team = SimpleNamespace()

    def check(name, result):
        def run(actual_team):
            assert actual_team is team
            calls.append(name)
            return result
        return run

    host = SimpleNamespace(
        mission_missing=check("mission", results[0]),
        repo_access_missing=check("repo", results[1]),
        claude_settings_missing=check("settings", results[2]),
    )
    module = load_session_module("init/hand_step_missing", host)
    assert module.hand_step_missing(team) == expected
    assert calls == expected_calls

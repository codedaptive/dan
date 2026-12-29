# codechi:test zit
import json
import shlex

import pytest

from dan.runtime.init.regenerate_launch import regenerate_launch


@pytest.mark.parametrize(
    "helper_model,written,refusal,team_harness,seat_harness",
    [
        pytest.param("claude-opus-5-5", ("orc", "helper", "app"), "", "claude", "", id="all-managed-seats"),
        pytest.param("claude-opus-5-5", ("orc", "app"), "Codex", "claude", 'harness = "codex"', id="codex-assistant"),
        pytest.param("claude-opus-5-5", (), "Codex", "codex", "", id="codex-team-default"),
        pytest.param("claude-opus-5-5", ("orc", "app"), "agy", "claude", 'harness = "agy"', id="agy-assistant"),
        pytest.param("claude-opus-5-5", (), "agy", "agy", "", id="agy-team-default"),
        pytest.param("claude-opus-5-5", ("orc", "app"), "grok", "claude", 'harness = "grok"', id="grok-assistant"),
        pytest.param("claude-opus-5-5", (), "grok", "grok", "", id="grok-team-default"),
        pytest.param(
            "gemini-helium-high",
            ("orc", "app"),
            "helper (helper): refused model gemini-helium-high from --model: "
            "model not allowed in this harness; allowed harnesses: agy",
            "claude", "",
            id="refused-assistant-continues-to-lane",
        ),
    ],
)
def test_regenerate_launch(runtime_session, shared_files, tmp_path, capsys, helper_model, written, refusal, team_harness, seat_harness):
    tool = tmp_path / "tool"
    root = tmp_path / "team-root"
    home = root / "team"
    runtime_session.TOOL_DIR = tool
    manifest = tmp_path / "team.toml"
    shared_files.write_text(manifest, f'''
product = "example"
repo = "{root / "design" / "repo-main"}"
repo_name = "repo"
worktree_root = "{root}"
base = "main"
mode = "lab"
model = "claude-opus-5-5"
harness = "{team_harness}"

[[assistants]]
name = "helper"
tier = "design"
model = "{helper_model}"
{seat_harness}

[[assistants]]
name = "visitor"
external = true
home = "{tmp_path / "visitor"}"

[[lanes]]
name = "app"
path = "."
''')
    t = runtime_session.Team(manifest)
    team = {"product": "example", "lanes": {"app": {"path": "."}}}
    sessions = {seat: {"id": f"{seat}-id"} for seat in ("orc", "helper", "app")}
    runtime_session.save_json(t.team_file, team)
    shared_files.ensure_folder(home / "launch")
    old = f"'{tool / 'bin/codeteam-statusline'}' '{home / 'questions.md'}'"
    for seat in ("orc", "helper", "app"):
        if seat in written or refusal not in ("Codex", "agy", "grok"):
            shared_files.write_text(home / "launch" / f"{seat}.sh", f"#!/bin/sh\n{old}\n")
    external = home / "launch" / "visitor.sh"
    shared_files.write(external, b"external script\r\n")

    regenerate_launch(runtime_session, t, team, sessions)

    output = [line.strip() for line in capsys.readouterr().out.splitlines()]
    for seat in written:
        path = home / "launch" / f"{seat}.sh"
        script = shared_files.read_text(path)
        assert "questions.md" not in script
        command = next(line for line in script.splitlines() if "--settings" in line)
        words = shlex.split(command)
        settings = json.loads(words[words.index("--settings") + 1])
        assert settings["statusLine"]["command"] == f"'{tool / 'bin/codeteam-statusline'}' '{home}'"
        assert f"launch {seat}: wrote {path}" in output
    assert shared_files.read_bytes(external) == b"external script\r\n"
    if refusal:
        assert any("WARN:" in line and refusal.lower() in line.lower() and "helper" in line for line in output)
        assert not any(line.startswith("launch helper: wrote") for line in output)
        if refusal in ("Codex", "agy", "grok"):
            for seat in set(("orc", "helper", "app")) - set(written):
                assert any("WARN:" in line and refusal.lower() in line.lower() and seat in line for line in output)
                assert not shared_files.exists(home / "launch" / f"{seat}.sh")
        else:
            assert shared_files.read_text(home / "launch" / "helper.sh") == f"#!/bin/sh\n{old}\n"

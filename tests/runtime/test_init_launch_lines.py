# codechi:test zit
import json
import shlex
from types import SimpleNamespace

from dan.runtime.init import create


def test_cmd_init_regenerates_managed_launch_lines(runtime_session, shared_files, tmp_path, monkeypatch, capsys):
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

[[assistants]]
name = "helper"
tier = "design"

[[assistants]]
name = "visitor"
external = true
home = "{tmp_path / "visitor"}"

[[lanes]]
name = "app"
path = "."
''')
    team = runtime_session.Team(manifest)
    shared_files.ensure_folder(home / "launch")
    old = f"'{tool / 'bin/codeteam-statusline'}' '{home / 'questions.md'}'"
    for seat in ("orc", "helper", "app"):
        shared_files.write_text(home / "launch" / f"{seat}.sh", f"#!/bin/sh\n{old}\n")
    external = home / "launch" / "visitor.sh"
    shared_files.write(external, b"external script\r\n")

    monkeypatch.setattr(create, "git", lambda *args, **kwargs: None)
    monkeypatch.setattr(create, "head_branch", lambda *args: "main")
    monkeypatch.setattr(create, "hand_step_missing", lambda *args: None)
    for name in ("add_docs_seat", "install_catalog", "make_designer_home", "trust_step",
                 "halt_new_team", "run_check_team"):
        monkeypatch.setattr(create, name, lambda *args: None)
    for name in ("run_land_entries", "add_herdr_team", "write_login_agents"):
        monkeypatch.setattr(create, name, lambda *args: [])
    for cls, names in (
        (create.Packages, ("refuse_unowned_packages",)),
        (create.Bundle, ("seed_claude_home",)),
        (create.Worktrees, ("ensure_worktree", "make_session_folders")),
        (create.Provision, ("provision_claude",)),
        (create.Roles, ("render_roles",)),
        (create.Scripts, ("write_restart_file",)),
    ):
        for name in names:
            monkeypatch.setattr(cls, name, lambda *args, **kwargs: None)
    monkeypatch.setattr(create.Worktrees, "v55_provision", lambda *args: None)

    create.cmd_init(runtime_session, team, SimpleNamespace(all_lanes=True, lanes="", dry_run=False))

    output = capsys.readouterr().out.splitlines()
    for seat in ("orc", "helper", "app"):
        script = shared_files.read_text(home / "launch" / f"{seat}.sh")
        assert "questions.md" not in script
        command = next(line for line in script.splitlines() if "--settings" in line)
        words = shlex.split(command)
        settings = json.loads(words[words.index("--settings") + 1])
        assert settings["statusLine"]["command"] == f"'{tool / 'bin/codeteam-statusline'}' '{home}'"
        assert any(line.strip().startswith(f"launch {seat}: wrote ") for line in output)
    assert shared_files.read_bytes(external) == b"external script\r\n"

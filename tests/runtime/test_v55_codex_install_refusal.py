# codechi:test zit
import re
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.hooks.zone_guard.code_package_folder import PACKAGE_MARKERS, code_package_folder
from dan.model.process import Result
from dan.runtime.init.create import cmd_init


@pytest.mark.parametrize("approval,dry_run,team_harness,seats", [
    pytest.param(None, False, False, ("helper",), id="missing"),
    pytest.param(False, False, False, ("helper",), id="false"),
    pytest.param(None, True, False, ("helper",), id="missing-dry-run"),
    pytest.param(False, True, False, ("helper",), id="false-dry-run"),
    pytest.param(True, True, False, (), id="approved-dry-run"),
    pytest.param(None, False, True, ("orc", "helper"), id="team-harness-missing"),
    pytest.param(False, False, True, ("orc", "helper"), id="team-harness-false"),
])
def test_cmd_init_checks_codex_install(runtime_session, shared_files, tmp_path, capsys, approval, dry_run, team_harness, seats):
    root = tmp_path / "team-root"
    manifest = tmp_path / "team.toml"
    shared_files.write_text(manifest, f'''
product = "example"
repo = "{root / "design" / "repo-main"}"
repo_name = "repo"
worktree_root = "{root}"
base = "main"
mode = "lab"
model = "claude-opus-5-5"
{('harness = "codex"' if team_harness else '')}

[[assistants]]
name = "helper"
tier = "design"
{('' if team_harness else 'harness = "codex"')}
''')
    ports = runtime_session.ports
    ports.package_rules = (PACKAGE_MARKERS, code_package_folder)
    ports.expand = runtime_session.expand
    ports.proc.programs["git"] = lambda request: (0, Result(0, b"main\n"))
    if approval is not None:
        install = Path(shared_files.expanduser("~/.codeteam/install.toml"))
        shared_files.ensure_folder(install.parent)
        shared_files.write_text(install, f"[harness]\ncodex = {str(approval).lower()}\n")
    team = runtime_session.Team(manifest)
    if team_harness and approval is False and not dry_run:
        shared_files.ensure_folder(team.home)
        shared_files.write_text(team.home / "MISSION.md", "A mission\n")
        settings = Path(shared_files.expanduser("~/.claude/settings.json"))
        shared_files.ensure_folder(settings.parent)
        shared_files.write_text(settings, '{"permissions": {"allow": ["moot_memory_search"]}}')
        ports.env["CODETEAM_GH"] = "gh"
        ports.proc.programs["gh"] = lambda request: (0, Result(0))
        assert runtime_session.hand_step_missing(team) is None
    before = {path: list(shared_files.walk(path)) for path in (root, team.root)}
    contents = {Path(folder) / name: shared_files.read_bytes(Path(folder) / name)
                for tree in before.values() for folder, _, names in tree for name in names}
    args = SimpleNamespace(all_lanes=True, lanes="", dry_run=dry_run)
    if approval:
        cmd_init(runtime_session, team, args)
        assert "dry run" in capsys.readouterr().out.lower()
    else:
        with pytest.raises(SystemExit) as error:
            cmd_init(runtime_session, team, args)
        for seat in seats:
            assert re.search(rf"(?<![\w./-]){seat}(?![\w./-])", str(error.value))
        assert "codex approval" in str(error.value).lower()
        captured = capsys.readouterr()
        assert "CODEX_HOME" not in f"{error.value}\n{captured.out}\n{captured.err}"
        assert not shared_files.exists(team.home / "codex")
        assert not shared_files.exists(Path(shared_files.expanduser("~/.claude.json")))
    assert {path: list(shared_files.walk(path)) for path in before} == before
    assert {path: shared_files.read_bytes(path) for path in contents} == contents

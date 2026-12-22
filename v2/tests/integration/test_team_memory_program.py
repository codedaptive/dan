# codechi:test rit
import io
import json
import os
import sys
from types import SimpleNamespace

import codeteam2.program as program
from codeteam2.cli import main


def test_team_memory_program(tmp_path, monkeypatch, capsys):
    home, repo = tmp_path / "home", tmp_path / "repo"
    home.mkdir()
    repo.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    monkeypatch.setenv("CODETEAM_SESSION", "orc")
    monkeypatch.setenv("PATH", os.environ.get("PATH", ""))
    monkeypatch.setenv("GIT_SSH_COMMAND", os.environ.get("GIT_SSH_COMMAND", ""))
    monkeypatch.setattr(program, "open_runtime", lambda *args, **kwargs: SimpleNamespace())
    monkeypatch.setattr(sys, "stdin", io.StringIO("handoff body\n"))
    program.loop_session.cache_clear()
    try:
        manifest = tmp_path / "team.toml"
        manifest.write_text(
            f'product = "e2eteam"\nrepo = {json.dumps(str(repo))}\n'
            f'worktree_root = {json.dumps(str(tmp_path / "team"))}\n'
            'repo_name = "e2eteam"\nbase = "main"\n'
        )
        team = program.open_team(manifest)
        team.ports.seats.session.team_file.write_text('{"lanes": {}}')
        backend = team.home / "ledger/memory-backend"
        assert not backend.exists()
        main(["handoff", str(manifest)])
        assert backend.read_text().strip() == "files"
        main(["handoff", str(manifest), "--read"])
        assert "handoff body" in capsys.readouterr().out
    finally:
        program.loop_session.cache_clear()

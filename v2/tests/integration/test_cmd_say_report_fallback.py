# codechi:test zit
import json
import sqlite3

import codeteam2.program as program
from codeteam2.cli import main


def test_director_report_fallback(tmp_path, monkeypatch, capsys, memory_net):
    home, repo, root = tmp_path / "home", tmp_path / "repo", tmp_path / "team"
    home.mkdir()
    repo.mkdir()
    reports = root / "design/Director-Test/ledger/reports"
    reports.mkdir(parents=True)
    manifest = tmp_path / "team.toml"
    manifest.write_text(
        f'product = "e2eteam"\nrepo = {json.dumps(str(repo))}\n'
        f'worktree_root = {json.dumps(str(root))}\n'
        'repo_name = "e2eteam"\nbase = "main"\norc_agent = "repo-orchestrator"\n'
        '[memory]\nrepo_url = "http://127.0.0.1:1/mcp"\n'
        '[[assistants]]\nname = "Director-Test"\nagent = "director"\ntier = "design"\n'
    )
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    monkeypatch.setenv("CODETEAM_SESSION", "Director-Test")
    program.loop_session.cache_clear()
    try:
        team = program.open_team(manifest)
        team.ports.seats.session.team_file.write_text('{"lanes": {}}')
        main(["say", str(manifest), "reports", "Director-Test", "REPORT",
              "2026-12-25-topic.md", "# Report body"])
        dest = reports / "2026-12-25-topic.md"
        assert dest.read_text() == "# Report body"
        assert dest.stat().st_mode & 0o777 == 0o600
        assert str(dest) in capsys.readouterr().out
        with sqlite3.connect(team.dir / "messages.db") as db:
            assert db.execute("SELECT COUNT(*) FROM messages").fetchone() == (0,)
        assert memory_net == []
    finally:
        program.loop_session.cache_clear()

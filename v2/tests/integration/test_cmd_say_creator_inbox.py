# codechi:test zit
import json

import codeteam2.program as program
from codeteam2.cli import main
from dan.fakes.clock import FakeClock
from dan.fakes.panes import FakePanes


def test_say_creator_creates_and_appends_inbox(tmp_path, monkeypatch, memory_net):
    home, repo, root = tmp_path / "home", tmp_path / "repo", tmp_path / "team"
    home.mkdir()
    repo.mkdir()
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
    monkeypatch.setattr(program, "open_panes", lambda session: FakePanes(FakeClock()))
    program.loop_session.cache_clear()
    try:
        team = program.open_team(manifest)
        team.ports.seats.session.team_file.write_text('{"lanes": {}}')
        inbox = home / ".local" / "state" / "ccdan" / "creator-inbox.log"
        main(["say", str(manifest), "creator", "Director-Test", "NOTE", "creator", "First message"])
        assert inbox.is_file()
        first = inbox.read_text().splitlines()
        assert len(first) == 1
        assert " | Director-Test | NOTE | First message" in first[0]
        main(["say", str(manifest), "creator", "Director-Test", "REQUEST", "creator", "Second message"])
        lines = inbox.read_text().splitlines()
        assert len(lines) == 2
        assert lines[0] == first[0]
        assert " | Director-Test | REQUEST | Second message" in lines[1]
        assert not (home / "devlop" / "team-codeteam").exists()
    finally:
        program.loop_session.cache_clear()

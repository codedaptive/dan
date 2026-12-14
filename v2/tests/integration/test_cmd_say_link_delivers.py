import importlib
import json
import re

from codeteam2.cli import main
from codeteam2.store import Store
from codeteam2.program import open_team as Team
from conftest import integration_module

pytestmark = integration_module


def test_cmd_say_link_delivers_and_logs(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    monkeypatch.setenv("CODETEAM_HERDR_BIN", "/usr/bin/false")
    monkeypatch.setenv("CODETEAM_CLAUDE_JSON", str(tmp_path / "claude.json"))
    monkeypatch.delenv("CODETEAM_SESSION", raising=False)
    monkeypatch.delenv("CODETEAM_MANIFEST", raising=False)
    monkeypatch.delenv("CODETEAM_MAIL_FORWARDED", raising=False)
    (tmp_path / "claude.json").write_text("{}")
    hosts = tmp_path / "home" / "devlop" / ".codeteam-hosts.json"
    hosts.parent.mkdir(parents=True)
    hosts.write_text(json.dumps({"machines": {}, "teams": {}}))
    teams = tmp_path / "teams"
    teams.mkdir()
    monkeypatch.setattr(importlib.import_module("dan.cli.peers"), "TEAMS", teams)
    for product in ("alpha", "beta"):
        (teams / f"{product}.toml").write_text(
            f'product = "{product}"\nrepo = {json.dumps(str(tmp_path / "repo"))}\n'
            f'base = "main"\nworktree_root = {json.dumps(str(tmp_path / product))}\n'
            + ('links = ["beta"]\n' if product == "alpha" else "")
        )
        team = Team(teams / f"{product}.toml")
        (team.home / "team.json").write_text(json.dumps({"lanes": {}}))

    main(["say", str(teams / "alpha.toml"), "link:beta", "Orc-Alpha", "NOTE", "Kong", "hello beta"])

    store = Store(tmp_path / "beta" / "team" / "v2" / "messages.db")
    try:
        messages = store.pending("orc")
        assert len(messages) == 1
        assert messages[0]["body"] == "[from team alpha] hello beta"
    finally:
        store.db.close()
    log = tmp_path / "team-links" / "alpha--beta.log"
    content = log.read_text() if log.exists() else ""
    assert re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d \| Orc-Alpha \| NOTE Kong \| hello beta\n", content)
    general = Team(teams / "alpha.toml").data.general
    assert "hello beta" not in (general.read_text() if general.exists() else "")

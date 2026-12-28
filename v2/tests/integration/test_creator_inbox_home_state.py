# codechi:test zit
from codeteam2.command_ports import command_ports
from dan.cli.for_creator import for_creator
from types import SimpleNamespace


def test_creator_inbox_uses_home_state(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("PATH", str(tmp_path))
    ports = command_ports()
    team = SimpleNamespace(data=SimpleNamespace(assistants={}))
    sender = SimpleNamespace(sender="Orc-Dan")
    for text in ("first message", "second message"):
        for_creator(ports, team, sender, "NOTE", "creator", text)
    inbox = tmp_path / ".local/state/ccdan/creator-inbox.log"
    assert inbox.is_file()
    assert [line.split(" | ")[1:] for line in inbox.read_text().splitlines()] == [
        ["Orc-Dan", "NOTE", "first message"],
        ["Orc-Dan", "NOTE", "second message"],
    ]
    assert not (tmp_path / "devlop/team-codeteam").exists()

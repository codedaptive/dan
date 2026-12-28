# codechi:test rit
"""Coverage for messages routed to the creator's inbox."""
from codeteam2.command_ports import command_ports
from dan.testing.commands import commands
from dan.cli.for_creator import for_creator
from types import SimpleNamespace

import pytest



@pytest.mark.parametrize("sender,assistants,kind,recipient,text,taken", [
    pytest.param("Orc-Codeteam", {}, "NOTE", "codeteam", "a gap in your fix", True, id="note-codeteam"),
    pytest.param("Orc-Codeteam", {}, "ANSWER", "codeteam", "BRANCHES: all mirrored", False, id="patrol-answer"),
    pytest.param("Designer-Codeteam", {"Designer-Codeteam": {"role": "designer"}}, "ANSWER", "codeteam",
                 "#1878: one still bites", True, id="designer-answer"),
    pytest.param("Hal", {"Hal": {"role": "designer"}}, "ANSWER", "codeteam", "a reply", True, id="named-designer"),
    pytest.param("hal", {"Hal": {"role": "designer"}}, "ANSWER", "codeteam", "a reply", True, id="designer-case"),
    pytest.param("Designer-Codeteam", {}, "ANSWER", "codeteam", "a reply", False, id="name-is-not-role"),
    pytest.param("Orc-Codeteam", {}, "NOTE", "CCDan", "a gap in your fix", True, id="note-ccdan"),
    pytest.param("Orc-Codeteam", {}, "ANSWER", "ccdan", "BRANCHES: all mirrored", False, id="patrol-answer-ccdan"),
    pytest.param("Designer-Codeteam", {"Designer-Codeteam": {"role": "designer"}}, "ANSWER", "ccdan",
                 "a reply", True, id="designer-answer-ccdan"),
    pytest.param("ccdan", {}, "NOTE", "creator", "a gap in your fix", True, id="ccdan-to-creator"),
    pytest.param("CCDan", {}, "NOTE", "Creator", "a gap in your fix", True, id="ccdan-case-to-creator"),
    pytest.param("ccdan", {}, "NOTE", "codeteam", "a gap in your fix", False, id="ccdan-to-codeteam"),
    pytest.param("CCDan", {}, "NOTE", "CCDan", "a gap in your fix", False, id="ccdan-to-self"),
    pytest.param("Codeteam", {}, "NOTE", "ccdan", "a gap in your fix", False, id="codeteam-to-ccdan"),
    pytest.param("codeteam", {}, "NOTE", "creator", "a gap in your fix", True, id="codeteam-to-creator"),
    pytest.param("Codeteam", {}, "NOTE", "creator", "a gap in your fix", True, id="codeteam-case-to-creator"),
    pytest.param("codeteam", {}, "NOTE", "codeteam", "a gap in your fix", False, id="codeteam-to-self"),
    pytest.param("Codeteam", {}, "NOTE", "codeteam", "a gap in your fix", False, id="codeteam-case-to-self"),
    pytest.param("Orc-Codeteam", {}, "ANSWER", "creator", "#4371: confirmed", True, id="answer-creator"),
    pytest.param("Orc-Codeteam", {}, "ANSWER", "Creator", "#4299, since 08:30", True, id="answer-creator-case"),
])
def test_for_creator(tmp_path, sender, assistants, kind, recipient, text, taken):
    inbox = tmp_path / "creator-inbox.log"
    from dan.testing import scheduler as loop
    loop.files.write_text(inbox, "existing mail\n")
    team = SimpleNamespace(data=SimpleNamespace(assistants=assistants))
    assert for_creator(commands(inbox=inbox), team, SimpleNamespace(sender=sender), kind, recipient, text) is taken
    lines = loop.files.read_text(inbox).splitlines()
    assert lines[0] == "existing mail"
    assert len(lines) == 1 + taken
    if taken:
        assert lines[1].split(" | ")[1:] == [sender, kind, text]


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

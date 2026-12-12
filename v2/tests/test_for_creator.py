"""Coverage for messages routed to the creator's inbox."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import cli  # noqa: E402


@pytest.mark.parametrize("sender,assistants,kind,recipient,text,taken", [
    pytest.param("Orc-Codeteam", {}, "NOTE", "codeteam", "a gap in your fix", True, id="note-codeteam"),
    pytest.param("Orc-Codeteam", {}, "ANSWER", "codeteam", "BRANCHES: all mirrored", False, id="patrol-answer"),
    pytest.param("Designer-Codeteam", {"Designer-Codeteam": {"role": "designer"}}, "ANSWER", "codeteam",
                 "#1878: one still bites", True, id="designer-answer"),
    pytest.param("Hal", {"Hal": {"role": "designer"}}, "ANSWER", "codeteam", "a reply", True, id="named-designer"),
    pytest.param("hal", {"Hal": {"role": "designer"}}, "ANSWER", "codeteam", "a reply", True, id="designer-case"),
    pytest.param("Designer-Codeteam", {}, "ANSWER", "codeteam", "a reply", False, id="name-is-not-role"),
    pytest.param("codeteam", {}, "NOTE", "creator", "a gap in your fix", True, id="codeteam-to-creator"),
    pytest.param("Codeteam", {}, "NOTE", "creator", "a gap in your fix", True, id="codeteam-case-to-creator"),
    pytest.param("codeteam", {}, "NOTE", "codeteam", "a gap in your fix", False, id="codeteam-to-self"),
    pytest.param("Codeteam", {}, "NOTE", "codeteam", "a gap in your fix", False, id="codeteam-case-to-self"),
    pytest.param("Orc-Codeteam", {}, "ANSWER", "creator", "#4371: confirmed", True, id="answer-creator"),
    pytest.param("Orc-Codeteam", {}, "ANSWER", "Creator", "#4299, since 08:30", True, id="answer-creator-case"),
])
def test_for_creator(tmp_path, sender, assistants, kind, recipient, text, taken):
    inbox = tmp_path / "creator-inbox.log"
    inbox.write_text("existing mail\n")
    team = SimpleNamespace(t=SimpleNamespace(assistants=assistants))
    with patch.object(cli.constants, "CREATOR_INBOX", inbox):
        assert cli.for_creator(team, SimpleNamespace(sender=sender), kind, recipient, text) is taken
    lines = inbox.read_text().splitlines()
    assert lines[0] == "existing mail"
    assert len(lines) == 1 + taken
    if taken:
        assert lines[1].split(" | ")[1:] == [sender, kind, text]

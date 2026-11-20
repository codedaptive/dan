"""The landing CLI's fresh option reaches only session mail."""
from types import SimpleNamespace
from unittest.mock import patch

from codeteam2 import cli
from test_say import FakeTeam, KONG, ORC


class RecordingStore:
    def __init__(self):
        self.rows = []

    def add(self, channel, sender, kind, recipient, target, text, ride=False, fresh=False):
        self.rows.append((target, kind, text, fresh))
        return len(self.rows)

    def mark(self, *args):
        pass


def test_exact_landing_argv_parses_and_queues_fresh():
    team, store = FakeTeam(), RecordingStore()
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *a: None))
    with patch.object(cli, "Team", return_value=team), patch.object(cli, "Runtime", return_value=rt), \
            patch.object(cli, "logger", return_value=lambda *_: None):
        cli.main(["say", "/fake/manifest.toml", "general", "codeteam", "--fresh", "REQUEST", "Kong", "review this"])
    assert store.rows == [("kong", "REQUEST", "review this", True)]


def test_plain_say_queues_unmarked():
    team, store = FakeTeam(), RecordingStore()
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *a: None))
    cli.cmd_say(team, rt, SimpleNamespace(channel="general", sender="codeteam", type="REQUEST", to="Kong", text=["review"]))
    assert store.rows == [("kong", "REQUEST", "review", False)]


def test_marked_broadcast_remains_unmarked():
    team, store = FakeTeam(), RecordingStore()
    team.sessions = lambda: [ORC, KONG]
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *a: None))
    cli.cmd_say(team, rt, SimpleNamespace(channel="general", sender="Orc-Codeteam", type="REQUEST", to="all", text=["review"], fresh=True))
    assert store.rows == [("kong", "REQUEST", "review", False)]


def test_nudge_still_queues_unmarked():
    team, store = FakeTeam(), RecordingStore()
    rt = SimpleNamespace(store=store, herdr=SimpleNamespace(notify=lambda *a: None))
    with patch.object(cli, "Team", return_value=team), patch.object(cli, "Runtime", return_value=rt), \
            patch.object(cli, "logger", return_value=lambda *_: None):
        cli.main(["nudge", "/fake/manifest.toml", "Kong"])
    assert store.rows == [("kong", "NOTE", "Carry on.", False)]

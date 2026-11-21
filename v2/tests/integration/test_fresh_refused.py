"""A refused fresh message holds back the mail behind it, and on release gets a new /clear before it goes alone."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from codeteam2.scheduler import Runtime
from codeteam2.store import Store
from test_v2 import FakeHerdr, FakeTeam

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration",
                                reason="integration group only")


def test_refused_fresh_bars_mail_behind_and_is_cleared_again_on_release(tmp_path):
    team = FakeTeam(tmp_path, ["a"])
    herdr = FakeHerdr({"a": "idle"})
    store = Store(tmp_path / "messages.db")
    rt = Runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    rt.workspace = lambda create=True: "w1"
    try:
        store.add("general", "codeteam", "REQUEST", "a", "a", "marked", fresh=True)
        rt.tick()                               # /clear
        herdr.refuse = "agent_blocked"
        rt.tick()                               # the marked message is refused and held
        herdr.refuse = None
        assert store.get(1)["state"] == "held"
        store.add("general", "codeteam", "REQUEST", "a", "a", "behind")
        rt.tick()                               # nothing: the mail behind waits for the held marked message
        herdr.status["a"] = "done"
        rt.tick()                               # released by the status change: a new /clear
        rt.tick()                               # the marked message alone
        herdr.seqs["a"] = 2
        rt.tick()                               # its turn ran: the mail behind it
        binary = Path(__file__).resolve().parents[2] / "bin" / "codeteam2"
        reply = f'\n(Reply or report with: {binary} say /m.toml general Coord-a ANSWER codeteam "<text>")'
        assert herdr.prompts == [
            ("a", "/clear"),
            ("a", "/clear"),
            ("a", "[codeteam] #1 REQUEST from codeteam to a:\nmarked" + reply),
            ("a", "[codeteam] #2 REQUEST from codeteam to a:\nbehind" + reply),
        ]
    finally:
        store.db.close()

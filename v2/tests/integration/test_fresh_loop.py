"""Fresh mail traverses the real v2 loop and temporary store."""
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


def test_fresh_loop_orders_clear_and_isolated_prompts(tmp_path):
    team = FakeTeam(tmp_path, ["a"])
    herdr = FakeHerdr({"a": "idle"})
    store = Store(tmp_path / "messages.db")
    rt = Runtime(team, log=lambda *_: None, herdr=herdr, store=store)
    rt.workspace = lambda create=True: "w1"
    try:
        store.add("general", "codeteam", "REQUEST", "a", "a", "before")
        store.add("general", "codeteam", "REQUEST", "a", "a", "marked", fresh=True)
        store.add("general", "codeteam", "REQUEST", "a", "a", "after")
        rt.tick()
        herdr.seqs["a"] = 2
        rt.tick()
        rt.tick()
        herdr.seqs["a"] = 3
        rt.tick()
        binary = Path(__file__).resolve().parents[2] / "bin" / "codeteam2"
        reply = f'\n(Reply or report with: {binary} say /m.toml general Coord-a ANSWER codeteam "<text>")'
        assert herdr.prompts == [
            ("a", "[codeteam] #1 REQUEST from codeteam to a:\nbefore" + reply),
            ("a", "/clear"),
            ("a", "[codeteam] #2 REQUEST from codeteam to a:\nmarked" + reply),
            ("a", "[codeteam] #3 REQUEST from codeteam to a:\nafter" + reply),
        ]
    finally:
        store.db.close()

"""A fresh delivery put back by redeliver goes again without a second clear."""
import os
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from test_fresh_plan import actions, item

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only")


def test_fresh_put_back_by_redeliver_goes_again_without_second_clear(tmp_path):
    from codeteam2.scheduler import Runtime
    from test_v2 import FakeHerdr, FakeStore, FakeTeam
    team, store = FakeTeam(tmp_path, ["a"]), FakeStore()
    rt = Runtime(team, log=lambda *_: None, herdr=FakeHerdr({"a": "idle"}), store=store)
    s = team.sessions()[0]
    mid = store.add("general", "codeteam", "REQUEST", "a", "a", "marked", fresh=True)
    st = {"a": {"cleared_for": mid}}
    rt.deliver(s, (mid,), st)
    rt.redeliver(s, (mid,), st)
    assert store.get(mid)["state"] == "queued"
    assert actions([item(mid, fresh=True)], st=st) == [("deliver", "a", (mid,))]

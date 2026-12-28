# codechi:test zut
import os
import sys
from pathlib import Path

import pytest


@pytest.mark.parametrize(
    "missing_uid",
    [
        pytest.param(True, id="no-getuid"),
        pytest.param(
            False,
            id="uid-on-read",
            marks=pytest.mark.skipif(not hasattr(os, "getuid"), reason="getuid unavailable"),
        ),
    ],
)
def test_local_slot(missing_uid, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[3] / "bin"))
    monkeypatch.delitem(sys.modules, "buildq.slot.wiring", raising=False)
    if missing_uid:
        monkeypatch.delattr(os, "getuid", raising=False)
    from buildq.slot.wiring import LocalSlot

    root = Path("slot-root")
    slot = LocalSlot(root)
    assert slot.root == root
    if not missing_uid:
        assert slot.uid == os.getuid()

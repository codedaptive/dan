# codechi:test zut
import os
from pathlib import Path

import pytest


@pytest.mark.parametrize("missing_uid", [True, False], ids=["no-getuid", "uid-on-read"])
def test_local_slot(missing_uid, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).parents[3] / "bin"))
    from buildq.slot.wiring import LocalSlot

    root = Path("slot-root")
    if missing_uid:
        monkeypatch.delattr(os, "getuid")
    try:
        slot = LocalSlot(root)
    except AttributeError:
        slot = None
    assert slot is not None
    assert slot.root == root
    if not missing_uid:
        assert slot.uid == os.getuid()

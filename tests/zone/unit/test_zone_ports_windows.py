# codechi:test zut
import os

import pytest

from dan.program.zone import zone_ports


@pytest.mark.parametrize("has_getuid", [True, False], ids=["getuid", "no-getuid"])
def test_zone_ports_uid(monkeypatch, has_getuid):
    uid = os.getuid() if hasattr(os, "getuid") else None
    if has_getuid and uid is None:
        pytest.skip("os.getuid is unavailable")
    monkeypatch.setattr(os, "environ", {"HOME": "/synthetic-home", "PATH": "/synthetic-path"})
    if not has_getuid:
        monkeypatch.delattr(os, "getuid", raising=False)
    assert zone_ports().uid == (uid if has_getuid else None)

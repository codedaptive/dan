# codechi:test zut
import importlib
import sys

import dan.program


def test_zone_import_without_resource(monkeypatch):
    original = importlib.import_module("dan.program.zone")
    monkeypatch.setattr(dan.program, "zone", getattr(dan.program, "zone", None), raising=False)
    monkeypatch.setitem(sys.modules, "resource", None)
    monkeypatch.delitem(sys.modules, "dan.program.zone", raising=False)

    fresh = importlib.import_module("dan.program.zone")

    assert fresh is not original
    assert callable(fresh.zone_ports)

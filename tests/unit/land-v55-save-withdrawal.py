"""Unit contract for saving a withdrawal record."""
import importlib
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_save_withdrawal")


def test_save_withdrawal_makes_directory_saves_and_returns_path(monkeypatch):
    events = []
    monkeypatch.setattr(Path, "mkdir", lambda path, *args, **kwargs: events.append(("mkdir", path, args, kwargs)))
    monkeypatch.setattr(cl, "save_record", lambda *args: events.append(("save", *args)))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected subprocess"))
    rec = {"change_id": "ID", "reason": "reason"}
    assert cl.save_withdrawal(SimpleNamespace(dir=Path("/team")), rec) == Path("/team/withdrawn/ID.json")
    assert events == [("mkdir", Path("/team/withdrawn"), (), {"exist_ok": True}),
                      ("save", Path("/team/withdrawn/ID.json"), rec)]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

"""Unit contracts for the waiting landing lookup."""
import importlib
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_waiting_landing", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize(("present", "record", "expected", "batch"), [
    pytest.param(True, '{"change_id": "ID"}', ["ID"], False, id="single"),
    pytest.param(False, '{"change_id": "ID"}', [], False, id="missing"),
    pytest.param(True, '{"batch": [{"change_id": "A"}, {"change_id": "B"}]}', ["A", "B"], True, id="batch"),
])
def test_waiting_landing_reads_change_or_returns_none(monkeypatch, present, record, expected, batch):
    accesses = []

    def is_file(path):
        accesses.append(("is_file", path))
        return present

    def read_text(path, *args, **kwargs):
        accesses.append(("read_text", path))
        return record

    monkeypatch.setattr(cl, "landing_members", lambda rec: rec["batch"] if batch else [rec], raising=False)
    monkeypatch.setattr(Path, "is_file", is_file)
    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected subprocess"))
    assert cl.waiting_landing(SimpleNamespace(dir=Path("/team"))) == expected
    if not batch:
        assert accesses == [("is_file", Path("/team/v55-landing.json"))] + (
            [("read_text", Path("/team/v55-landing.json"))] if present else [])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

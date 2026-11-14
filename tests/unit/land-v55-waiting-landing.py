"""Unit contracts for the waiting landing lookup."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_waiting_landing", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.mark.parametrize(("present", "expected"), [(True, "ID"), (False, None)])
def test_waiting_landing_reads_change_or_returns_none(monkeypatch, present, expected):
    accesses = []

    def is_file(path):
        accesses.append(("is_file", path))
        return present

    def read_text(path, *args, **kwargs):
        accesses.append(("read_text", path))
        return '{"change_id": "ID"}'

    monkeypatch.setattr(Path, "is_file", is_file)
    monkeypatch.setattr(Path, "read_text", read_text)
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected subprocess"))
    assert cl.waiting_landing(SimpleNamespace(dir=Path("/team"))) == expected
    assert accesses == [("is_file", Path("/team/v55-landing.json"))] + (
        [("read_text", Path("/team/v55-landing.json"))] if present else [])


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

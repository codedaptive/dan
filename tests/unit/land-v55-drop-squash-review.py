"""Unit contract for removing a withdrawn squash's review."""
import importlib
import subprocess
from pathlib import Path
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_v55_drop_squash_review")


def test_drop_squash_review_removes_both_records_missing_ok(monkeypatch):
    removed = []
    monkeypatch.setattr(Path, "unlink", lambda path, *, missing_ok=False: removed.append((path, missing_ok)))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected subprocess"))
    assert cl.drop_squash_review(SimpleNamespace(dir=Path("/team")), "ID") is None
    assert removed == [(Path("/team/approvals/ID.json"), True), (Path("/team/sent-back/ID.json"), True)]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

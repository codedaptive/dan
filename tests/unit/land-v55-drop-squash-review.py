"""Unit contract for removing a withdrawn squash's review."""
import importlib.machinery
import importlib.util
import subprocess
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

ROOT = Path(__file__).resolve().parents[2]
loader = importlib.machinery.SourceFileLoader("cl_v55_drop_squash_review", str(ROOT / "bin" / "codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_drop_squash_review_removes_both_records_missing_ok(monkeypatch):
    removed = []
    monkeypatch.setattr(Path, "unlink", lambda path, *, missing_ok=False: removed.append((path, missing_ok)))
    monkeypatch.setattr(subprocess, "run", lambda *a, **k: pytest.fail("unexpected subprocess"))
    assert cl.drop_squash_review(SimpleNamespace(dir=Path("/team")), "ID") is None
    assert removed == [(Path("/team/approvals/ID.json"), True), (Path("/team/sent-back/ID.json"), True)]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

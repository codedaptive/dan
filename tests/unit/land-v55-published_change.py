"""Published change lookup contracts."""
import importlib.machinery
import importlib.util
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_published_change", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


@pytest.fixture
def rows(monkeypatch):
    data = [{"change_id": "abcdef", "commit": "old"}, {"change_id": "abcdef", "commit": "new"}, {"change_id": "abcxyz", "commit": "other"}]
    monkeypatch.setattr(cl, "published_rows", lambda team: data)
    return SimpleNamespace()


def test_exact_match_uses_last_publication(rows):
    assert cl.published_change(rows, "abcdef") == {"change_id": "abcdef", "commit": "new"}


def test_unique_prefix(rows):
    assert cl.published_change(rows, "abcde") == {"change_id": "abcdef", "commit": "new"}


def test_no_match(rows):
    assert cl.published_change(rows, "missing") is None


def test_ambiguous_different_ids_die(rows, capsys):
    with pytest.raises(SystemExit):
        cl.published_change(rows, "abc")
    assert "ambiguous" in capsys.readouterr().err


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

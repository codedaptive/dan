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


@pytest.mark.parametrize("change, expected", [
    pytest.param("abcdef", {"change_id": "abcdef", "commit": "new"}, id="exact-last"),
    pytest.param("abcde", {"change_id": "abcdef", "commit": "new"}, id="unique-prefix"),
    pytest.param("missing", None, id="no-match"),
])
def test_published_change(rows, change, expected):
    result = cl.published_change(rows, change)
    if expected is None:
        assert result is None
    else:
        assert result == expected


def test_ambiguous_different_ids_die(rows, capsys):
    with pytest.raises(SystemExit):
        cl.published_change(rows, "abc")
    assert "ambiguous" in capsys.readouterr().err


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

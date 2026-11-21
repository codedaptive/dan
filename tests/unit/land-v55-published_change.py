"""Published change lookup contracts."""
import importlib
import sys
from types import SimpleNamespace

import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_published_change")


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

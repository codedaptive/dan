from pathlib import Path
from types import SimpleNamespace

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_approval_record", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("content, expected", [
    pytest.param('{"commit_id":"A","reviewed":"R","fix":"patch\\n"}',
                 {"commit_id": "A", "reviewed": "R", "fix": "patch\n"}, id="object"),
    pytest.param("not json", None, id="invalid-json"),
    pytest.param("[]", None, id="list"),
    pytest.param("null", None, id="null"),
    pytest.param('"string"', None, id="string"),
])
def test_approval_record_content(monkeypatch, content, expected):
    monkeypatch.setattr(Path, "is_file", lambda self: True)
    monkeypatch.setattr(Path, "read_text", lambda self: content)
    result = cl.approval_record(SimpleNamespace(dir=Path("team")), "id")
    if expected is None:
        assert result is None
    else:
        assert result == expected


@pytest.mark.parametrize("error", [FileNotFoundError(), PermissionError()])
def test_missing_or_unreadable_record_is_none(monkeypatch, error):
    def fail(self):
        raise error
    monkeypatch.setattr(Path, "is_file", lambda self: True)
    monkeypatch.setattr(Path, "read_text", fail)
    assert cl.approval_record(SimpleNamespace(dir=Path("team")), "id") is None


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

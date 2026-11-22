"""The moves record reader returns an object or an empty record."""
from pathlib import Path
from unittest.mock import patch

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_moves_record_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_missing_file_is_empty(tmp_path):
    assert cl.moves_record(tmp_path / "missing.json") == {}


def test_unreadable_file_is_empty(tmp_path):
    path = tmp_path / "moves.json"
    path.write_text('{}')
    with patch.object(Path, "read_text", side_effect=PermissionError("unreadable")):
        assert cl.moves_record(path) == {}


@pytest.mark.parametrize("text, expected", [
    pytest.param('{"a": "failed: boom", "b": "later"}', {"a": "failed: boom", "b": "later"}, id="object"),
    pytest.param("not json", {}, id="bad-json"),
    pytest.param("[]", {}, id="list"),
    pytest.param("null", {}, id="null"),
    pytest.param("3", {}, id="number"),
])
def test_moves_record(tmp_path, text, expected):
    path = tmp_path / "moves.json"
    path.write_text(text)
    assert cl.moves_record(path) == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

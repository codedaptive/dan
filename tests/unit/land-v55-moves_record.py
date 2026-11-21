"""The moves record reader returns an object or an empty record."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_moves_record_test", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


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

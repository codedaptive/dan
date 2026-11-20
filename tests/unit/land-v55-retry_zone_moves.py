"""Retry failure keeps the original record for the next pass."""
import importlib.machinery
import importlib.util
import os
from pathlib import Path
import subprocess
from types import SimpleNamespace
from unittest.mock import Mock, patch

import pytest

loader = importlib.machinery.SourceFileLoader("cl_retry_zone_moves_test", str(Path(__file__).resolve().parents[2] / "bin/codeteam-land"))
spec = importlib.util.spec_from_loader(loader.name, loader)
cl = importlib.util.module_from_spec(spec)
with patch.dict(os.environ, SSH_AUTH_SOCK="/tmp/test-agent.sock"), patch.object(subprocess, "run", return_value=SimpleNamespace(stdout="", returncode=0)):
    loader.exec_module(cl)


def test_jj_error_leaves_record_byte_identical_and_reports_one_line(tmp_path, monkeypatch, capsys):
    path = tmp_path / "v55-moves.json"
    original = b'{ "a" : "requests", "b": "later" }\n'
    path.write_bytes(original)
    team = SimpleNamespace(dir=tmp_path, v55=True, m={"base": "main"}, notify=Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "jj.toml"))
    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=cl.codeteam_jj.JjError("move broke")))
    cl.retry_zone_moves(team)
    assert path.read_bytes() == original
    assert capsys.readouterr().err.splitlines() == ["v55 zone moves not retried: move broke"]


def test_null_record_retries_with_no_zones(tmp_path, monkeypatch):
    (tmp_path / "v55-moves.json").write_text("null")
    team = SimpleNamespace(dir=tmp_path, v55=True, m={"base": "main"}, notify=Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "jj.toml"))
    move = Mock()
    monkeypatch.setattr(cl, "move_zones_onto", move)

    cl.retry_zone_moves(team)

    move.assert_called_once_with(team, "main", [], tmp_path / "jj.toml")


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

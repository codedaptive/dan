"""Retry failure keeps the original record for the next pass."""
from types import SimpleNamespace
from unittest.mock import MagicMock, Mock, call

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_retry_zone_moves_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_jj_error_leaves_record_untouched_and_reports_one_line(tmp_path, monkeypatch, capsys):
    directory = MagicMock()
    path = directory.__truediv__.return_value
    path.is_file.return_value = True
    team = SimpleNamespace(dir=directory, v55=True, m={"base": "main"}, notify=Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "jj.toml"))
    monkeypatch.setattr(cl, "moves_record", Mock(return_value={"a": "requests", "b": "later"}))
    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=cl.codeteam_jj.JjError("move broke")))
    cl.retry_zone_moves(team)
    cl.move_zones_onto.assert_called_once_with(team, "main", ["a", "b"], tmp_path / "jj.toml")
    assert path.mock_calls == [call.is_file()]
    assert capsys.readouterr().err.splitlines() == ["v55 zone moves not retried: move broke"]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

"""Retry failure keeps the original record for the next pass."""
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_retry_zone_moves_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_jj_error_leaves_record_untouched_and_reports_one_line(tmp_path, monkeypatch, capsys):
    path = tmp_path / cl.MOVES_FILE
    path.write_text('{}')
    team = SimpleNamespace(dir=tmp_path, v55=True, m={"base": "main"}, notify=Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "jj.toml"))
    monkeypatch.setattr(cl, "moves_record", Mock(return_value={"a": "conflicted", "b": "later"}))
    monkeypatch.setattr(cl, "move_zones_onto", Mock(side_effect=cl.codeteam_jj.JjError("move broke")))
    cl.retry_zone_moves(team)
    cl.move_zones_onto.assert_called_once_with(team, "main", ["a", "b"], tmp_path / "jj.toml", published=None)
    assert path.read_text() == '{}'
    assert capsys.readouterr().err.splitlines() == ["v55 zone moves not retried: move broke"]


@pytest.mark.parametrize("rows, published", [
    ("", None),
    ('{"zone":"app"}\n{"zone":"web"}\n', "web"),
], ids=["empty", "last-published"])
def test_retry_zone_moves_published(tmp_path, monkeypatch, rows, published):
    (tmp_path / cl.MOVES_FILE).write_text('{"app":"conflicted","web":"later"}')
    (tmp_path / cl.PUBLISHED_FILE).write_text(rows)
    team = SimpleNamespace(dir=tmp_path, v55=True, m={"base": "main"})
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "jj.toml"))
    monkeypatch.setattr(cl, "move_zones_onto", Mock())

    cl.retry_zone_moves(team)

    cl.move_zones_onto.assert_called_once_with(team, "main", ["app", "web"], tmp_path / "jj.toml",
                                               published=published)


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

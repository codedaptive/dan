"""Retrying malformed move records keeps or removes them according to the outcome."""
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_retry_zone_moves_record_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


@pytest.mark.parametrize("contents", [b"null", b"[]"], ids=["null", "array"])
@pytest.mark.parametrize("failed", [False, True], ids=["success", "jj-error"])
def test_damaged_record_retry(tmp_path, monkeypatch, capsys, contents, failed):
    path = tmp_path / "v55-moves.json"
    path.write_bytes(contents)
    team = SimpleNamespace(dir=tmp_path, root=tmp_path, repo=tmp_path / "repo", v55=True,
                           m={"base": "main"}, notify=Mock())
    monkeypatch.setattr(cl, "jj_config", Mock(return_value=tmp_path / "jj.toml"))
    monkeypatch.setattr(cl.codeteam_jj, "squash_out", Mock(return_value="change"))
    monkeypatch.setattr(cl, "approved_commit", Mock(return_value="approved"))
    move = Mock(side_effect=cl.codeteam_jj.JjError("jj missing") if failed else None, return_value={})
    monkeypatch.setattr(cl.codeteam_jj, "move_zones", move)
    retry_move = Mock(wraps=cl.move_zones_onto)
    monkeypatch.setattr(cl, "move_zones_onto", retry_move)

    cl.retry_zone_moves(team)

    if failed:
        assert path.read_bytes() == contents
        assert capsys.readouterr().err == "v55 zone moves not retried: jj missing\n"
    else:
        retry_move.assert_called_once_with(team, "main", [], tmp_path / "jj.toml", published=None)
        assert not path.exists()
        assert capsys.readouterr().err == ""
    team.notify.assert_not_called()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

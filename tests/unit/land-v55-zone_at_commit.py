"""Unit contracts for a zone's squash commit (zone_squash_commit) and the zone whose squash is at a commit
(zone_at_commit)."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock, call

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_zone_at_commit", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})

TEAM = SimpleNamespace(repo=Path("/repo"), root=Path("/root"))
CFG = Path("/cfg")


@pytest.mark.parametrize("change, resolved, expected", [
    pytest.param("ch", ("ch", "C1"), "C1", id="resolved"),
    pytest.param(None, None, None, id="no-squash-out"),
    pytest.param("ch", "several", None, id="several-squashes"),
])
def test_zone_squash_commit(monkeypatch, change, resolved, expected):
    monkeypatch.setattr(cl, "zone_squash", Mock(return_value=change))

    def resolve(repo, revision, *, config):
        if resolved == "several":
            raise cl.codeteam_jj.JjError("change ch names 2 squashes at refs/wuji/squash/, not one")
        return resolved

    monkeypatch.setattr(cl.codeteam_jj, "resolve_revision", Mock(side_effect=resolve))
    assert cl.zone_squash_commit(TEAM, "app", CFG) == expected
    cl.zone_squash.assert_called_once_with(TEAM, "app", CFG)
    assert cl.codeteam_jj.resolve_revision.call_args_list == ([] if change is None else [call(TEAM.repo, "ch", config=CFG)])


@pytest.mark.parametrize("commit, what, expected, asked", [
    pytest.param("C2", "approve X", "nofolder", ["nofolder"], id="first-match-without-folder"),
    pytest.param("C9", "approve X", None, ["nofolder", "first", "second", "third"], id="none-dies"),
    pytest.param("C9", None, None, ["nofolder", "first", "second", "third"], id="none-without-what-is-none"),
])
def test_zone_at_commit(monkeypatch, capsys, commit, what, expected, asked):
    monkeypatch.setattr(cl, "v55_zones", Mock(return_value=["nofolder", "first", "second", "third"]))
    monkeypatch.setattr(Path, "is_dir", lambda self: self.name != "nofolder")
    commits = {"nofolder": "C2", "first": "C1", "second": "C2", "third": None}
    monkeypatch.setattr(cl, "zone_squash_commit", Mock(side_effect=lambda team, zone, cfg: commits[zone]))
    if expected is None and what is not None:
        with pytest.raises(SystemExit) as caught:
            cl.zone_at_commit(TEAM, commit, CFG, what)
        assert caught.value.code == 5
        assert capsys.readouterr().err == "approve X: no zone's squash out is at C9\n"
    else:
        assert cl.zone_at_commit(TEAM, commit, CFG, what) == expected
    assert cl.zone_squash_commit.call_args_list == [call(TEAM, zone, CFG) for zone in asked]


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

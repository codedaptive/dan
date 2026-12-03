from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

import importlib
import pytest

setup = importlib.import_module("land-v55-setup")

cl = setup.load_entry("cl_report_moved_zone", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_report_moved_zone_changed_delegates(monkeypatch, capsys):
    team = SimpleNamespace(m={}, c=lambda key, default: default, notify=Mock())
    move = SimpleNamespace(squash="changed", squash_commit="webnew", conflicts={})
    keep = Mock()
    monkeypatch.setattr(cl, "keep_moved_approval", keep, raising=False)
    monkeypatch.setattr(cl, "save_approval", Mock())

    cl.report_moved_zone(team, "zone/web", move, "main", "webchange", "webold", Path("cfg"))

    keep.assert_called_once_with(team, "zone/web", move, "main", "webchange", "webold", Path("cfg"))
    team.notify.assert_not_called()
    cl.save_approval.assert_not_called()
    assert capsys.readouterr() == ("", "")


@pytest.mark.parametrize("squash,dropped,expected", [
    pytest.param("unchanged", False, "webnew", id="unchanged-kept"),
    pytest.param("unchanged", True, None, id="unchanged-dropped"),
    pytest.param("changed", False, "webnew", id="changed-kept"),
    pytest.param("changed", True, None, id="changed-dropped"),
])
def test_report_moved_zone_approval_after_send_back(tmp_path, monkeypatch, squash, dropped, expected):
    team = SimpleNamespace(dir=tmp_path, repo=tmp_path, m={}, c=lambda key, default: default, notify=Mock())
    move = SimpleNamespace(squash=squash, squash_commit="webnew", conflicts={})
    if squash == "changed":
        monkeypatch.setattr(cl.codeteam_jj, "unchanged_since", lambda *args, **kwargs: True)
    cl.save_approval(team, "web", "webold", "review", None)
    if dropped:
        cl.drop_approval(team, "web", "webnew")

    cl.report_moved_zone(team, "zone/web", move, "main", "webchange", "webold", Path("cfg"))

    assert (cl.approval_record(team, "web", "webnew") or {}).get("commit_id") == expected
    assert cl.approved_commit(team, "web", "webnew") == expected


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

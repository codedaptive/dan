import importlib
import json
import sys
from contextlib import nullcontext
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_move_zones_onto", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})


def test_move_zones_onto(tmp_path, monkeypatch, capsys):
    (tmp_path / "zwt/web").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path, m={}, c=lambda key, default: default, notify=Mock())
    fake = SimpleNamespace(JjError=cl.codeteam_jj.JjError, resolve_revision=Mock(return_value=("xchange", "aaa")),
                           squash_out=Mock(return_value="xchange"),
                           move_zones=Mock(return_value={"zone/web": SimpleNamespace(status="failed",
                                                                                     error="cannot read the squash")}))
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    cl.save_approval(team, "web", "old", "review", None)
    approval = tmp_path / "approvals" / "old.json"
    before = approval.read_bytes()

    cl.move_zones_onto(team, "main", ["web"], tmp_path / "cfg")

    record = json.loads((tmp_path / cl.MOVES_FILE).read_text())["web"]
    assert approval.read_bytes() == before
    assert list(approval.parent.iterdir()) == [approval]
    assert record == "failed: cannot read the squash"
    assert capsys.readouterr().out == "zone/web: failed: cannot read the squash\n"
    assert team.notify.call_args.args == ("orc", "NOTE", "move of zone/web failed: cannot read the squash")


def test_move_zones_onto_waits_to_widen(tmp_path, monkeypatch, capsys):
    (tmp_path / "zwt/orc").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path, m={}, c=lambda key, default: default)
    error = cl.codeteam_jj.JjError("folder busy")
    error.answer = {"outcome": "busy", "exit": 4,
                    "lines": ["the lock /repo/.git/wuji/locks/folders.lock is held by pid 4242"]}
    widen = Mock(side_effect=[error, None])
    moved = SimpleNamespace(status="moved", conflicts={}, squash=None, squash_commit=None)
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(
        JjError=type(error), squash_out=Mock(return_value=None),
        move_zones=Mock(return_value={"zone/orc": moved}),
        zit_lock=lambda *args, **kwargs: nullcontext(), widen_folder=widen))
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=Mock()))

    cl.move_zones_onto(team, "main", ["orc"], tmp_path / "cfg", published="orc")

    assert widen.call_count == 2
    assert "not widened" not in capsys.readouterr().err


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

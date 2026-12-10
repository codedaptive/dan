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

    cl.move_zones_onto(team, "main", ["web"])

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

    cl.move_zones_onto(team, "main", ["orc"], published="orc")

    assert widen.call_count == 2
    assert "not widened" not in capsys.readouterr().err


@pytest.mark.parametrize("change, calls", [
    pytest.param("unchanged", 1, id="unchanged"),
    pytest.param("positions", 2, id="positions"),
    pytest.param("squash", 2, id="squash"),
    pytest.param("squash-commit", 2, id="squash-commit"),
    pytest.param("other-zone-squash", 1, id="published-refused-other-zone-squash"),
])
def test_retry_zone_moves_refused_backoff(tmp_path, monkeypatch, capsys, change, calls):
    (tmp_path / "zwt/web").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path, m={}, v55=True,
                           c=lambda key, default: default, notify=Mock())
    error = "no squash-of"
    refused = SimpleNamespace(status="refused", conflicts={}, squash=None, squash_commit=None, error=error)
    fake = SimpleNamespace(JjError=cl.codeteam_jj.JjError, squash_out=Mock(return_value="change1"),
                           resolve_revision=Mock(return_value=("change1", "a" * 40)),
                           move_zones=Mock(return_value={"zone/web": refused}))
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    moves = tmp_path / cl.MOVES_FILE
    positions = tmp_path / cl.POSITIONS_FILE
    initial = {"web": "failed-after-publish"}
    if change == "other-zone-squash":
        (tmp_path / "zwt/app").mkdir(parents=True)
        (tmp_path / cl.PUBLISHED_FILE).write_text(json.dumps({"zone": "web"}) + "\n")
        initial["app"] = "failed-after-publish"
        fake.move_zones.return_value["zone/app"] = refused
    moves.write_text(json.dumps(initial))
    positions.write_text(json.dumps({"refs": {"refs/heads/main": "a" * 40}}))

    cl.retry_zone_moves(team)
    record = json.loads(moves.read_text())
    assert "refused" in record["web"] and error in record["web"]
    if change == "other-zone-squash":
        assert record["app"].startswith("refused") and error in record["app"]
        assert fake.move_zones.call_args.kwargs["published"] == "zone/web"
        assert set(fake.move_zones.call_args.args[2]) == {"zone/web", "zone/app"}
    else:
        lines = capsys.readouterr().out.splitlines()
        assert len(lines) == 1 and "zone/web" in lines[0] and error in lines[0]
        team.notify.assert_called_once()
        assert team.notify.call_args.args[1] == "NOTE"
        assert "zone/web" in team.notify.call_args.args[2] and error in team.notify.call_args.args[2]
    assert fake.move_zones.call_count == 1
    before = moves.read_bytes()

    if change == "positions":
        positions.write_text(json.dumps({"refs": {"refs/heads/main": "b" * 40}}))
    elif change == "squash":
        fake.squash_out.return_value = "change2"
    elif change == "squash-commit":
        fake.resolve_revision.return_value = ("change1", "b" * 40)
    elif change == "other-zone-squash":
        fake.squash_out.side_effect = lambda *args: "change2" if args[-1] == "zone/app" else "change1"
    cl.retry_zone_moves(team)
    assert fake.move_zones.call_count == calls
    if change in {"unchanged", "other-zone-squash"}:
        assert moves.read_bytes() == before
    if change == "unchanged":
        assert capsys.readouterr().out == ""
        team.notify.assert_called_once()


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

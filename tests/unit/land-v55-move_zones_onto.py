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
    assert team.notify.call_args.args == ("orc", "NOTE", "zone moves: failed: cannot read the squash (1): web")


@pytest.mark.parametrize("record_commit, made_after, resolves, expected", [
    pytest.param("aaa", False, True, {"zone/web": "aaa"}, id="same-commit"),
    pytest.param("bbb", False, True, {}, id="older-than-approval"),
    pytest.param("bbb", None, True, {}, id="unreadable-approval-order"),
    pytest.param("bbb", True, True, {"zone/web": "bbb"}, id="after-approval"),
    pytest.param("bbb", True, False, {}, id="divergent-squash"),
])
def test_move_zones_onto_approval_direction(tmp_path, monkeypatch, record_commit, made_after, resolves, expected):
    (tmp_path / "zwt/web").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path, m={},
                           c=lambda key, default: default, notify=Mock())
    resolve = (Mock(return_value=("change", "aaa")) if resolves
               else Mock(side_effect=cl.codeteam_jj.JjError("change names 2 squashes")))
    fake = SimpleNamespace(JjError=cl.codeteam_jj.JjError, resolve_revision=resolve,
                           squash_out=Mock(return_value="change"), move_zones=Mock(return_value={}))
    monkeypatch.setattr(cl, "codeteam_jj", fake)
    monkeypatch.setattr(cl, "made_after_approval", Mock(return_value=made_after), raising=False)
    cl.save_approval(team, "web", record_commit, "review", None)

    cl.move_zones_onto(team, "main", ["web"])

    assert fake.move_zones.call_args.kwargs["approved"] == expected


@pytest.mark.parametrize("record_commit, made_after, resolves, squash, tokens", [
    pytest.param("bbb", False, True, None,
                 ("standing_approval", "found none for aaa", "the approval names bbb", "made before"), id="before-current"),
    pytest.param("bbb", None, True, "pending",
                 ("standing_approval", "found none for aaa", "the approval names bbb", "cannot be read"), id="unreadable"),
    pytest.param("bbb", None, False, "pending", ("squash_commit", "no single commit for change"), id="no-single-commit"),
    pytest.param(None, None, True, "pending", (), id="no-record"),
])
def test_move_zones_onto_unrecorded_approval(tmp_path, monkeypatch, capsys, record_commit, made_after, resolves, squash, tokens):
    (tmp_path / "zwt/orc").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path, m={},
                           c=lambda key, default: default, notify=Mock())
    resolve = (Mock(return_value=("change", "aaa")) if resolves
               else Mock(side_effect=cl.codeteam_jj.JjError("change names 2 squashes")))
    moved = SimpleNamespace(status="moved", conflicts={}, squash=squash, squash_commit="new")
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(
        JjError=cl.codeteam_jj.JjError, resolve_revision=resolve, squash_out=Mock(return_value="change"),
        move_zones=Mock(return_value={"zone/orc": moved}), zit_lock=lambda *args, **kwargs: nullcontext(),
        widen_folder=Mock()))
    monkeypatch.setattr(cl, "made_after_approval", Mock(return_value=made_after), raising=False)
    if record_commit:
        cl.save_approval(team, "orc", record_commit, "review", None)

    cl.move_zones_onto(team, "main", ["orc"])

    lines = [line for line in capsys.readouterr().out.splitlines()
             if line.startswith("zone/orc: approval not re-recorded:")]
    assert len(lines) == (1 if tokens else 0)
    if tokens:
        assert all(token in lines[0] for token in tokens)
        assert lines[0].endswith("; the move left it pending") == (squash == "pending")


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
        assert team.notify.call_args.args[2] == "zone moves: refused by ccwuji: no squash-of (1): web"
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


@pytest.mark.parametrize("statuses, held, first_move, extra, notes, request_zone", [
    pytest.param(["later"] * 3, False, False, {}, ["zone moves: not moved: busy (1): web"], None, id="busy-three-passes"),
    pytest.param(["later"] * 3, True, False, {}, ["zone moves: not moved: a running landing holds its squash (1): web"], None, id="held-three-passes"),
    pytest.param(["later", "later", "moved"], False, False, {}, ["zone moves: not moved: busy (1): orc", "zone moves: moved onto main (1): orc"], None, id="later-then-moved"),
    pytest.param(["moved"], False, True, {}, [], None, id="first-move"),
    pytest.param(["conflicted"] * 3, False, False, {}, [], "web", id="same-conflicts"),
    pytest.param(["later"] * 2, False, False, {"app": "later", "orc": "moved"}, ["zone moves: not moved: busy (2): web, app; moved onto main (1): orc"], None, id="grouped-then-unchanged"),
    pytest.param(["later"], False, False, {"app": "conflicted"}, ["zone moves: not moved: busy (1): web"], "app", id="busy-and-conflicted"),
])
def test_retry_zone_moves_notes_on_record_change(tmp_path, monkeypatch, statuses, held, first_move, extra, notes, request_zone):
    zone = "orc" if statuses[-1] == "moved" else "web"
    for name in (zone, *extra):
        (tmp_path / "zwt" / name).mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path, m={}, v55=True,
                           c=lambda key, default: default, notify=Mock())
    moves = [{f"zone/{name}": SimpleNamespace(status=value, conflicts={"abc123": ("src/a.py",)}
              if value == "conflicted" else {}, squash=None, squash_commit=None, error=None)
              for name, value in {zone: status, **{k: v for k, v in extra.items() if i == 0 or v != "moved"}}.items()}
             for i, status in enumerate(statuses)]
    monkeypatch.setattr(cl, "codeteam_jj", SimpleNamespace(
        JjError=cl.codeteam_jj.JjError, squash_out=Mock(return_value=None), move_zones=Mock(side_effect=moves),
        zit_lock=lambda *args, **kwargs: nullcontext(), widen_folder=Mock()))
    monkeypatch.setattr(cl, "time", SimpleNamespace(sleep=Mock()))
    if held:
        (tmp_path / cl.LANDING_FILE).write_text(json.dumps({"zone": "web", "change_id": "C1", "commit": "X"}))
    if first_move:
        cl.move_zones_onto(team, "main", [zone])
    else:
        (tmp_path / cl.MOVES_FILE).write_text(json.dumps({name: "failed-after-publish" for name in (zone, *extra)}))
    for _ in range(len(statuses) if not first_move else 2):
        cl.retry_zone_moves(team)

    sent = [call.args for call in team.notify.call_args_list if call.args[1] == "NOTE"]
    assert sent == [("orc", "NOTE", text) for text in notes]
    requests = [call.args for call in team.notify.call_args_list if call.args[1] == "REQUEST"]
    assert len(requests) == (1 if request_zone else 0)
    if request_zone:
        assert requests[0][:2] == (f"Coord-{request_zone}", "REQUEST")
        assert f"zone/{request_zone}" in requests[0][2]


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-q"]))

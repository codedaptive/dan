"""Failed zone moves remain visible; a failure is reported unless the record already holds it."""
import importlib
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import ANY, Mock, call

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_move_zones_test", env={"SSH_AUTH_SOCK": "/tmp/test-agent.sock"})
ZoneMove = cl.codeteam_jj.ZoneMove


@pytest.fixture
def setup(tmp_path, monkeypatch):
    (tmp_path / "zwt/a").mkdir(parents=True)
    team = SimpleNamespace(root=tmp_path, dir=tmp_path, repo=tmp_path / "repo", notify=Mock(), c=lambda key, default: default,
                           m={})
    jj = SimpleNamespace(squash_out=Mock(return_value="change"), resolve_revision=Mock(return_value=("change", "commit")),
                         JjError=cl.codeteam_jj.JjError, move_zones=Mock())
    monkeypatch.setattr(cl, "codeteam_jj", jj)
    monkeypatch.setattr(cl, "approval_record", Mock(return_value={"commit_id": "commit"}))
    monkeypatch.setattr(cl, "widen_zone_folder", Mock())  # a moved folder's widen is not under test here
    return team, jj


def flip_after_snapshot(monkeypatch, target, first):
    """Path.is_dir answers first for target the first time it is asked and the opposite after; returns the asks."""
    real_is_dir = Path.is_dir
    seen = []

    def is_dir(folder):
        if folder == target:
            seen.append(folder)
            return first if len(seen) == 1 else not first
        return real_is_dir(folder)

    monkeypatch.setattr(Path, "is_dir", is_dir)
    return seen


@pytest.mark.parametrize(
    "failures, notes, output, recorded",
    [
        (["divergent squash: two commits", "divergent squash: two commits"],
         ["zone moves: failed: divergent squash: two commits (1): a"],
         ["zone/a: failed: divergent squash: two commits"], "failed: divergent squash: two commits"),
        (["divergent squash: two commits", "rebase exited 1: boom"],
         ["zone moves: failed: divergent squash: two commits (1): a", "zone moves: failed: rebase exited 1: boom (1): a"],
         ["zone/a: failed: divergent squash: two commits", "zone/a: failed: rebase exited 1: boom"],
         "failed: rebase exited 1: boom"),
    ],
    ids=["same-failure", "changed-failure"],
)
def test_failed_zone_record_and_notifications(setup, capsys, failures, notes, output, recorded):
    team, jj = setup
    jj.move_zones.side_effect = [{"zone/a": ZoneMove("failed", {}, None, None, failure)} for failure in failures]
    for _ in failures:
        cl.move_zones_onto(team, "main", ["a"])
    assert team.notify.call_args_list == [call("orc", "NOTE", note) for note in notes]
    assert capsys.readouterr().out.splitlines() == output
    path = team.dir / "v55-moves.json"
    assert path.is_file(), "failed zone must remain listed for retry"
    assert json.loads(path.read_text()) == {"a": recorded}


def test_same_failure_after_put_off_pass_is_sent_again(setup, capsys):
    team, jj = setup
    jj.move_zones.side_effect = [
        {"zone/a": ZoneMove("failed", {}, None, None, "divergent squash: two commits")},
        {"zone/a": ZoneMove("later", {}, None, None, None)},
        {"zone/a": ZoneMove("failed", {}, None, None, "divergent squash: two commits")},
    ]
    path = team.dir / "v55-moves.json"
    cl.move_zones_onto(team, "main", ["a"])
    cl.move_zones_onto(team, "main", ["a"])
    assert json.loads(path.read_text()) == {"a": "later"}
    cl.move_zones_onto(team, "main", ["a"])
    assert len(team.notify.call_args_list) == 3
    assert team.notify.call_args_list[0] == call("orc", "NOTE", "zone moves: failed: divergent squash: two commits (1): a")
    recipient, kind, message = team.notify.call_args_list[1].args
    assert (recipient, kind) == ("orc", "NOTE") and message == "zone moves: not moved: busy (1): a"
    assert team.notify.call_args_list[2] == call("orc", "NOTE", "zone moves: failed: divergent squash: two commits (1): a")
    assert capsys.readouterr().out.splitlines() == [
        "zone/a: failed: divergent squash: two commits", "zone/a: not moved: busy; it moves at a later pass",
        "zone/a: failed: divergent squash: two commits",
    ]
    assert json.loads(path.read_text()) == {"a": "failed: divergent squash: two commits"}


@pytest.mark.parametrize("failure", ["failed: boom", "failed-after-publish"])
def test_missing_failed_zone_remains_without_repeated_report(setup, capsys, failure):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"b": failure}))
    jj.move_zones.return_value = {}

    cl.move_zones_onto(team, "main", ["b"])

    team.notify.assert_not_called()
    assert capsys.readouterr().out == ""
    assert path.is_file(), "missing failed zone must remain listed for retry"
    assert json.loads(path.read_text()) == {"b": failure}


@pytest.mark.parametrize("concurrent_record, expected", [
    (None, {"b": "failed: boom"}),
    ({"a": "later", "b": "failed: boom", "c": "later"}, {"b": "failed: boom", "c": "later"}),
    ({"a": cl.PUBLISHED_MARK + "later", "b": "failed: boom"},
     {"a": cl.PUBLISHED_MARK + "later", "b": "failed: boom"}),
    ({"b": cl.PUBLISHED_MARK + "failed: boom"}, {"b": cl.PUBLISHED_MARK + "failed: boom"}),
], ids=["existing", "concurrent-writer", "concurrent-published-mover", "both-kept-marked-wins"])
def test_missing_failed_zone_remains_when_another_moves(setup, monkeypatch, concurrent_record, expected):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"a": "later", "b": "failed: boom"}))

    def move(*args, **kwargs):
        if concurrent_record is not None:
            path.write_text(json.dumps(concurrent_record))
        return {"zone/a": ZoneMove("moved", {}, None, None, None)}

    jj.move_zones.side_effect = move
    monkeypatch.setattr(cl, "report_moved_zone", Mock())

    cl.move_zones_onto(team, "main", ["a", "b"])

    assert path.is_file(), "missing failed zone must remain after another zone moves"
    assert json.loads(path.read_text()) == expected


def test_missing_put_off_zone_is_dropped(setup):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"b": "later"}))
    jj.move_zones.return_value = {}

    cl.move_zones_onto(team, "main", ["b"])

    assert not path.exists()


def test_non_object_record_is_replaced_and_failure_notified(setup):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text('["a"]')
    jj.move_zones.return_value = {"zone/a": ZoneMove("failed", {}, None, None, "boom")}

    cl.move_zones_onto(team, "main", ["a"])

    assert json.loads(path.read_text()) == {"a": "failed: boom"}
    team.notify.assert_called_once_with("orc", "NOTE", "zone moves: failed: boom (1): a")


def test_folder_appears_after_snapshot_keeps_failure_without_note(setup, monkeypatch):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"b": "failed: boom"}))
    jj.move_zones.return_value = {}
    seen = flip_after_snapshot(monkeypatch, team.root / "zwt/b", False)
    cl.move_zones_onto(team, "main", ["b"])

    assert json.loads(path.read_text()) == {"b": "failed: boom"}
    jj.move_zones.assert_called_once_with(team.repo, "main", {}, approved={},
                                          published=None, try_lock=ANY)
    team.notify.assert_not_called()
    assert len(seen) == 1


def test_folder_vanishes_after_snapshot_move_result_decides_record(setup, monkeypatch):
    team, jj = setup
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps({"b": "failed: boom"}))
    target = team.root / "zwt/b"
    jj.move_zones.return_value = {"zone/b": ZoneMove("later", {}, None, None, None)}
    seen = flip_after_snapshot(monkeypatch, target, True)
    cl.move_zones_onto(team, "main", ["b"])

    jj.move_zones.assert_called_once_with(team.repo, "main", {"zone/b": target},
                                          approved={"zone/b": "commit"},
                                          published=None, try_lock=ANY)
    assert json.loads(path.read_text()) == {"b": "later"}
    assert len(seen) == 1


@pytest.mark.parametrize("published, previous, expected", [
    ("a", {"b": "published: later", "e": "failed: disk"},
     {"a": "published: failed-after-publish", "b": "published: failed-after-publish",
      "c": "later", "d": "failed-after-publish", "e": "failed: disk"}),
    ("c", {"b": "published: later", "e": "failed: disk"},
     {"a": "failed-after-publish", "b": "published: failed-after-publish",
      "c": "published: later", "d": "failed-after-publish", "e": "failed: disk"}),
    ("a", {"b": "published: later", "c": "published: failed: old", "e": "failed: disk"},
     {"a": "published: failed-after-publish", "b": "published: failed-after-publish",
      "c": "published: later", "d": "failed-after-publish", "e": "failed: disk"}),
], ids=["published-mover", "published-held", "previously-published-held"])
@pytest.mark.parametrize("interrupt", [False, True], ids=["during-move", "interrupted"])
def test_move_zones_records_all_pending_before_first_move(setup, published, previous, expected, interrupt):
    team, jj = setup
    for zone in ("b", "c", "d"):
        (team.root / "zwt" / zone).mkdir()
    path = team.dir / "v55-moves.json"
    path.write_text(json.dumps(previous))
    (team.dir / cl.LANDING_FILE).write_text(json.dumps({"change_id": "held", "commit": "held", "zone": "c"}))
    snapshots = []

    def move(*args, **kwargs):
        snapshots.append(json.loads(path.read_text()) if path.exists() else {})
        if interrupt:
            raise KeyboardInterrupt
        return {}

    jj.move_zones.side_effect = move
    if interrupt:
        with pytest.raises(KeyboardInterrupt):
            cl.move_zones_onto(team, "main", ["a", "b", "c", "d", "e"], published=published)
        assert json.loads(path.read_text()) == expected
    else:
        cl.move_zones_onto(team, "main", ["a", "b", "c", "d", "e"], published=published)
        assert snapshots == [expected, expected]


folderless_move = importlib.import_module("land-v55-setup").folderless_move
moved_deck_team = importlib.import_module("land-v55-setup").moved_deck_team
git_out = importlib.import_module("land-v55-setup").git_out


@pytest.mark.parametrize("previously_deferred, squash", [
    pytest.param(False, "none", id="unlisted"),
    pytest.param(True, "none", id="previously-deferred"),
    pytest.param(False, "on-base", id="on-base-unlisted"),
    pytest.param(True, "on-base", id="on-base-previously-deferred"),
    pytest.param(False, "old-base", id="old-base-unlisted"),
])
def test_already_moved_zone_not_relisted_when_published_zone_busy(moved_deck_team, capsys, previously_deferred, squash):
    cl, team = moved_deck_team
    zones = ["web", "deck"]
    cl.move_zones_onto(team, "main", zones, published="web")
    assert git_out(team.repo, "rev-parse", "zone/deck") == git_out(team.repo, "rev-parse", "main")
    assert git_out(team.root / "zwt/deck", "rev-parse", "HEAD") == git_out(team.repo, "rev-parse", "main")
    if squash != "none":
        parent = "main" if squash == "on-base" else "main^"
        commit = git_out(team.repo, "commit-tree", f"{parent}^{{tree}}", "-p", parent,
                         "-m", "deck squash\n\nWuji-Change-Id: qrstuvwx")
        git_out(team.repo, "update-ref", "refs/wuji/squash/deck", commit)
    team.notify.reset_mock()
    capsys.readouterr()
    if previously_deferred:
        (team.dir / "v55-moves.json").write_text(json.dumps({"deck": "later", "web": "published: later"}))

    with cl.codeteam_jj.zit_lock(team.repo, "zone/web"):
        cl.move_zones_onto(team, "main", zones, published="web")

    record = json.loads((team.dir / "v55-moves.json").read_text())
    assert record["web"] == "published: later"
    if squash == "old-base":
        assert record["deck"] == "later"
        return
    assert "deck" not in record
    deck_notes = [note for note in team.notify.call_args_list if "deck" in str(note)]
    if previously_deferred:
        assert "zone/deck: moved" in capsys.readouterr().out.splitlines()
        assert team.notify.call_args_list == [call("orc", "NOTE", "zone moves: moved onto main (1): deck")]
    else:
        assert deck_notes == []


@pytest.mark.parametrize("batch, expected", [
    pytest.param(False, {("zone/web", frozenset({"zone/web", "zone/deck"}))}, id="single-publish"),
    pytest.param(True, {("zone/web", frozenset({"zone/web"})),
                        ("zone/deck", frozenset({"zone/deck"}))}, id="folderless-batch"),
])
def test_folderless_zone_in_after_publish_call(folderless_move, batch, expected):
    cl, team, move = folderless_move
    if batch:
        cl.mark_published_moves(team, ["web", "deck"])

    cl.move_zones_onto(team, "main", ["web", "deck"], published="web")

    assert {(c.kwargs["published"], frozenset(c.args[2])) for c in move.call_args_list} == expected
    assert not (team.root / "zwt/deck").exists()


@pytest.mark.parametrize("change, calls", [
    pytest.param("unchanged", 1, id="folderless-unchanged"),
    pytest.param("positions", 2, id="folderless-positions"),
    pytest.param("squash", 2, id="folderless-squash"),
])
def test_folderless_retry_refused_backoff(folderless_move, change, calls):
    cl, team, move = folderless_move
    moves = team.dir / cl.MOVES_FILE
    positions = team.dir / cl.POSITIONS_FILE
    moves.write_text(json.dumps({"deck": "published: failed-after-publish"}))
    positions.write_text(json.dumps({"refs": {"refs/heads/main": "a" * 40}}))
    (team.dir / cl.PUBLISHED_FILE).write_text(json.dumps({"zone": "deck"}) + "\n")
    if change == "squash":
        first = git_out(team.repo, "commit-tree", "main^{tree}", "-p", "main",
                        "-m", "first squash\n\nWuji-Change-Id: qrstuvwx")
        git_out(team.repo, "update-ref", "refs/wuji/squash/deck", first)

    cl.retry_zone_moves(team)

    value = json.loads(moves.read_text())["deck"].removeprefix("published: ")
    assert value.startswith("refused@") and "no squash-of" in value
    assert move.call_count == 1
    if change == "positions":
        positions.write_text(json.dumps({"refs": {"refs/heads/main": "b" * 40}}))
    elif change == "squash":
        second = git_out(team.repo, "commit-tree", "main^{tree}", "-p", "main",
                         "-m", "second squash\n\nWuji-Change-Id: qrstuvwx")
        git_out(team.repo, "update-ref", "refs/wuji/squash/deck", second)
    cl.retry_zone_moves(team)
    assert move.call_count == calls
    assert not (team.root / "zwt/deck").exists()


if __name__ == "__main__":
    raise SystemExit(pytest.main([__file__, "-q"]))

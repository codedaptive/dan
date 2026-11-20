"""lane_hold_moved holds an entry whose member moved: written, one NOTE per moved member, one stderr line."""
import io
import json
import sys
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share"))
from lane_hold_moved import lane_hold_moved

OLD = "1111111111222222222233333333334444444444"
NEW = "aaaaaaaaaabbbbbbbbbbccccccccccdddddddddd"
OTHER = "9999999999888888888877777777776666666666"
RECORDS = {"w1": {"branch": "wo/A/w1", "zone": "A"}, "w2": {"branch": "wo/B/w2", "zone": "B"}}


def team():
    return SimpleNamespace(repo=Path("/repo"), wo=RECORDS.__getitem__, notify=Mock())


def session_of(t, zone):
    return f"Coord-{zone}"


def test_moved_member_holds_writes_notifies_and_returns_true(tmp_path):
    t = team()
    p = tmp_path / "w1.json"
    entry = {"wo": "w1", "wos": ["w1", "w2"], "tips": [["w1", OLD], ["w2", OTHER]], "review": "land"}
    p.write_text(json.dumps(entry))
    heads = {"wo/A/w1": OLD, "wo/B/w2": NEW}
    err = io.StringIO()
    with redirect_stderr(err):
        held = lane_hold_moved(t, p, entry, [("w1", OLD), ("w2", OTHER)], session_of,
                               lambda repo, branch: heads[branch])
    assert held is True
    assert entry["hold"] is True
    assert json.loads(p.read_text()) == {"wo": "w1", "wos": ["w1", "w2"], "tips": [["w1", OLD], ["w2", OTHER]],
                                         "review": "land", "hold": True}
    t.notify.assert_called_once_with(
        "Coord-B", "NOTE",
        "w2: its branch moved past the tip queued for landing (9999999999 -> aaaaaaaaaa), so its queue entry is held. "
        "To land the new commits: land-cancel w2, then land w2.")
    assert err.getvalue() == ("w1: held; branches moved past their queued tips: w2 9999999999 -> aaaaaaaaaa; "
                              "land-cancel w1, then land w1\n")


def test_unmoved_entry_returns_false_and_touches_nothing(tmp_path):
    t = team()
    p = tmp_path / "w1.json"
    p.write_text('{"wo": "w1"}')
    entry = {"wo": "w1", "wos": ["w1"], "tip": OLD, "review": "land"}
    err = io.StringIO()
    with redirect_stderr(err):
        held = lane_hold_moved(t, p, entry, [("w1", OLD)], session_of, lambda repo, branch: OLD)
    assert held is False
    assert "hold" not in entry
    assert p.read_text() == '{"wo": "w1"}'
    t.notify.assert_not_called()
    assert err.getvalue() == ""

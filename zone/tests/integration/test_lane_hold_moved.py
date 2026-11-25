"""lane_hold_moved holds an entry whose member moved: written, one NOTE per moved member, one stderr line."""
import datetime as dt
import io
import json
from contextlib import redirect_stderr
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock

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
    before = dt.datetime.now(dt.timezone.utc).replace(microsecond=0)
    with redirect_stderr(err):
        held = lane_hold_moved(t, p, entry, [("w1", OLD), ("w2", OTHER)], session_of,
                               lambda repo, branch: heads[branch])
    after = dt.datetime.now(dt.timezone.utc)
    assert held is True
    hold = entry["hold"]
    assert isinstance(hold, dict)
    assert hold.keys() == {"by", "at", "because"}
    assert hold["by"] == "codeteam-land"
    assert hold["because"] == "branches moved past their queued tips: w2 9999999999 -> aaaaaaaaaa"
    at = dt.datetime.fromisoformat(hold["at"])
    assert at.tzinfo is not None
    assert at.utcoffset() == at.astimezone().utcoffset()
    assert at.microsecond == 0
    assert hold["at"] == at.isoformat(timespec="seconds")
    assert before <= at <= after
    assert json.loads(p.read_text()) == {"wo": "w1", "wos": ["w1", "w2"], "tips": [["w1", OLD], ["w2", OTHER]],
                                         "review": "land", "hold": hold}
    (session, kind, note), = [call.args for call in t.notify.call_args_list]
    assert (session, kind) == ("Coord-B", "NOTE")
    assert all(token in note for token in ("w2", "9999999999 -> aaaaaaaaaa", "land-cancel w2", "land w2"))
    assert err.getvalue().count("\n") == 1
    assert all(token in err.getvalue() for token in ("w1", "w2 9999999999 -> aaaaaaaaaa", "land-cancel w1", "land w1"))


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

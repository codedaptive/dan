# codechi:test zut
import datetime as dt
import json

import pytest

from dan.patrol.request_age_lines import request_age_lines
from dan.patrol.request_rebases import request_rebases


@pytest.mark.parametrize(
    "rebases,checks,held,expected",
    [
        pytest.param(2, None, frozenset(), [], id="two-rebases-no-checks"),
        pytest.param(3, None, frozenset(), ["loop: REBASED wo-a 3+ times"], id="three-rebases"),
        pytest.param(1, '{"carried_from": "a"}\n{"carried_from": "b"}\n'
                     '{"other": 1}\n{"carried_from": "c"}\n', frozenset(),
                     ["loop: REBASED wo-a 3+ times"], id="three-check-records"),
        pytest.param(0, '{"carried_from": "a"}\ngarbage\n{"carried_from": "b"}\n',
                     frozenset(), [], id="two-check-records-and-garbage"),
        pytest.param("5", None, frozenset(), [], id="string-count"),
        pytest.param(4, None, frozenset({"loop"}), [], id="held-zone"),
    ],
)
def test_request_rebases(patrol_inputs, tmp_path, rebases, checks, held, expected):
    land = tmp_path / "land"
    files = patrol_inputs(land).files
    if checks is not None:
        files.ensure_folder(land / "checks")
        files.write_text(land / "checks" / "wo-a.jsonl", checks)
    records = [{"zone": "loop", "wo": "wo-a", "rebases": rebases}]
    assert request_rebases(files, land, records, held) == expected


@pytest.mark.parametrize("rebases, old_lead, expected", [
    pytest.param(3, False, ["loop: REBASED wo-a 3+ times"], id="rebased"),
    pytest.param(0, True, ["loop: OLD LEAD on wo-a, started over 4 h ago"], id="old-lead-not-rebased"),
])
def test_request_age_lines(patrol_inputs, tmp_path, rebases, old_lead, expected):
    now = 1_800_000_000
    land = tmp_path / "land"
    tree = tmp_path / "work" / "wo-a"
    files = patrol_inputs(land, tree, now=now).files
    st = {"loop": {}}
    if old_lead:
        folder = tmp_path / "session" / "subagents"
        files.ensure_folder(folder)
        stamp = dt.datetime.fromtimestamp(now - 5 * 3600, dt.timezone.utc).isoformat()
        recent = dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat()
        rows = [{"type": "user", "timestamp": stamp, "message": {"content": f"Work in {tree}"}},
                {"type": "user", "timestamp": recent, "message": {"content": "Continue working"}}]
        files.write_text(folder / "agent-lead42.jsonl", "".join(json.dumps(row) + "\n" for row in rows))
        files.write_text(folder / "agent-lead42.meta.json", json.dumps({"description": "lead"}))
        st = {"loop": {"transcript": str(tmp_path / "session.jsonl")}}
    records = [{"zone": "loop", "wo": "wo-a", "tree": str(tree), "rebases": rebases}]
    assert request_age_lines(files, land, records, st, now, frozenset()) == expected

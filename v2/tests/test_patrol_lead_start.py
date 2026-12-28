# codechi:test zut
import datetime as dt
import json

import pytest

from dan.patrol.lead_start import lead_start


@pytest.mark.parametrize(
    "hours,state,held,tree_exists,expected",
    [
        pytest.param(5, "quiet", frozenset(), True,
                     ["loop: OLD LEAD on wo-a, started over 4 h ago"], id="old-alive"),
        pytest.param(3, "quiet", frozenset(), True, [], id="recent-alive"),
        pytest.param(4, "quiet", frozenset(), True, [], id="exactly-four-hours"),
        pytest.param(5, "handed back", frozenset(), True, [], id="handed-back"),
        pytest.param(5, "quiet", frozenset({"loop"}), True, [], id="held-zone"),
        pytest.param(5, "quiet", frozenset(), False, [], id="missing-tree"),
    ],
)
def test_lead_start(patrol_inputs, tmp_path, hours, state, held, tree_exists, expected):
    now = 1_800_000_000
    tree = tmp_path / "work" / "wo-a"
    folder = tmp_path / "session" / "subagents"
    files = patrol_inputs(tmp_path, now=now).files
    files.ensure_folder(folder)
    if tree_exists:
        files.ensure_folder(tree)
    stamp = dt.datetime.fromtimestamp(now - hours * 3600, dt.timezone.utc).isoformat()
    recent = dt.datetime.fromtimestamp(now, dt.timezone.utc).isoformat()
    rows = [{"type": "user", "timestamp": stamp, "message": {"content": f"Work in {tree}"}},
            {"type": "user", "timestamp": recent, "message": {"content": "Continue working"}}]
    if state == "handed back":
        rows.append({"type": "assistant", "timestamp": recent, "message": {"content": [
            {"type": "tool_use", "id": "handback", "name": "SubagentHandback", "input": {}}
        ]}})
    files.write_text(folder / "agent-lead42.jsonl", "".join(json.dumps(row) + "\n" for row in rows))
    files.write_text(folder / "agent-lead42.meta.json", json.dumps({"description": "lead"}))
    records = [{"zone": "loop", "wo": "wo-a", "tree": str(tree)}]
    st = {"loop": {"transcript": str(tmp_path / "session.jsonl")}}
    assert lead_start(files, records, st, now, held) == expected
